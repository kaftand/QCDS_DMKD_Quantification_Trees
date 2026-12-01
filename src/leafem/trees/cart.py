"""A Gini CART builder written to be *the same function* as sklearn's, not an approximation.

Why reimplement a tree builder sklearn already ships in C: the next step must change what counts as
a valid split -- zeroing the information gain of a split whose child would receive no calibration
rows -- and that has to happen inside the split loop, so the split loop has to be ours.  A post-hoc
repair pass can only overwrite a decision after the fact, leaving every node below it chosen for a
partition that no longer exists.

This module does only the parity half.  `split_filter` is the single seam the next step will use,
and when it is None -- the default -- the builder must be indistinguishable from
``sklearn.tree.DecisionTreeClassifier(criterion="gini")``: same node_count, same children, same
features, same thresholds to the bit, same impurity/value, same leaf assignment.
tests/unit/test_cart_parity.py pins that, and the threshold semantics below are why it can be
bit-exact rather than merely close.

Semantics replicated, each standing for a specific sklearn behaviour
--------------------------------------------------------------------
candidate separation      EPSILON=1e-7, see _best_split.
float32 data, double    sklearn casts X to float32 but stores thresholds in a float64 array, and the
threshold             midpoint is not rounded back to float32 -- its values land between float32
                      neighbours.  X comparisons are float32; the threshold itself is double.  The
                      the threshold is `a/2 + b/2` (overflow-safe), and if that is not strictly below
                      b it is RESET to a -- it is not nudged upward.
candidate set           one candidate between each pair of consecutively *distinct* sorted values,
                        both sides required to hold >= min_samples_leaf rows.
selection quantity      candidates are ranked by the PROXY -(n_right*imp_right + n_left*imp_left),
                        compared with a single strict `>` across every candidate of every visited
                        feature -- not per-feature-then-across.  The absolute improvement is computed
                        only for the winner, and only to apply the min_impurity_decrease stop, whose
                        default (0.0) admits slightly NEGATIVE improvements.
feature order           features are DRAWN without replacement, Fisher-Yates, from our_rand_r -- even
                        at max_features=None -- with constant features hoisted to the tail.  So a tie
                        falls to whichever tied feature the draw reached first: there is no tie rule,
                        and random_state changes the shape of an otherwise deterministic tree.
                        so the earliest feature holding the best improvement is kept.
node ids                pre-order: node created, then left subtree, then right.  Required for
                        children_left/children_right to compare equal, not merely to be correct.
value                   class *proportions*, shape (node, 1, k).
stop rules              pure node, n < min_samples_split, depth == max_depth, no admissible
                        candidate, best improvement <= 1e-7.

Cost model: per node O(p * k * n_node), via per-feature orderings that are merge-partitioned down
the recursion (never re-sorted) and k cumsums over the node.  That is CART's presort complexity;
sorting inside the recursion would be O(p * n_node log n_node) per node and is what makes a Python
builder unbearably slow.

Out of scope on purpose: ``max_features`` (sklearn draws per-node feature subsets from an internal
RNG, so parity there means reproducing its sampling stream too; the project's gini path never sets
it, and this raises rather than silently diverging), sample weights, and all other criteria.
"""
from __future__ import annotations

import numpy as np

__all__ = ["GiniTree", "TREE_LEAF", "TREE_UNDEFINED", "IMPROVEMENT_EPSILON"]

TREE_LEAF = -1
TREE_UNDEFINED = -2
RAND_R_MAX = 2147483647              # sklearn/tree/_utils.pxd: (1 << 31) - 1
DEFAULT_SEED = 1                     # sklearn/utils/_random.pxd; _our_rand_r_py(0)==_our_rand_r_py(1)
# sklearn/tree/_partitioner.pxd: `cdef const float32_t FEATURE_THRESHOLD = 1e-7`.  _splitter.pyx
# imports THAT constant, so one number does two jobs: it decides which features are hoisted as
# constant (which narrows every later rand_int draw, i.e. it is part of the RNG contract) and it is
# the separation a candidate pair must clear.  I had 1e-8 here, which hoists features sklearn does
# not, and a wrong hoist perturbs the stream for the remainder of the build rather than locally.
FEATURE_THRESHOLD = np.float32(1e-7)


class RandR:
    """sklearn's `our_rand_r` (sklearn/utils/_random.pxd): xorshift32, reduced mod 2**31.

        if seed == 0: seed = DEFAULT_SEED
        seed ^= uint32(seed << 13); seed ^= (seed >> 17); seed ^= uint32(seed << 5)
        return seed % (RAND_R_MAX + 1)

    Validated against sklearn.utils._random._our_rand_r_py, the Python hook sklearn ships precisely to
    test this function.  `rand_int` is sklearn/tree/_utils.pyx: `low + our_rand_r(state) % (high-low)`.
    """

    __slots__ = ("state",)

    def __init__(self, seed):
        self.state = int(seed) & 0xFFFFFFFF

    def next(self):
        s = self.state
        if s == 0:
            s = DEFAULT_SEED
        s ^= (s << 13) & 0xFFFFFFFF
        s ^= (s >> 17)
        s ^= (s << 5) & 0xFFFFFFFF
        self.state = s
        return s % (RAND_R_MAX + 1)

    def rand_int(self, low, high):
        """A random integer in [low, high), exactly as sklearn's rand_int."""
        return low + self.next() % (high - low)

    def advance(self, k):
        """Burn k draws.  Diagnostic only: inject a stream offset at one node to find where our
        consumption diverges from sklearn's."""
        for _ in range(int(k)):
            self.next()


IMPROVEMENT_EPSILON = 1e-7           # sklearn's TREE_IMPROVEMENT_EPSILON


def _midpoints(a, b):
    """Vector form of _midpoint.  Halves per term (never (a+b)/2), and the degenerate branch resets to
    `a`; computed in float64 from float32 inputs, exactly as the scalar version does."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    t = a / 2.0 + b / 2.0
    return np.where((t == b) | ~np.isfinite(t), a, t)


def _midpoint(a, b):
    """sklearn's threshold, verbatim: ``a / 2.0 + b / 2.0``, with the degenerate branch it uses.

    Two details that are not interchangeable with ``(a + b) / 2``:
      * the halving is done per term -- the C source comments "sum of halves is used to avoid
        infinite value", and a/2+b/2 is overflow-free where a+b is not, on large-magnitude features;
      * if the result is not strictly below the larger value it is set to `a` (the previous value),
        not nudged upward by nextafter.  nudge-and-continue is a different threshold, and the row
        sitting on it goes to the other child.
    The values are float32 elements, so each half is exact and the sum is evaluated in double, which
    is why sklearn's stored thresholds land between float32 neighbours.
    """
    a, b = float(np.float32(a)), float(np.float32(b))
    t = a / 2.0 + b / 2.0
    if t == b or t == float("inf") or t == float("-inf"):
        t = a
    return t


class _NodeArrays:
    """Growable pre-order node storage, mirroring what sklearn hands out as `tree_`."""

    def __init__(self):
        self.children_left, self.children_right = [], []
        self.feature, self.threshold = [], []
        self.impurity, self.n_node_samples, self.value = [], [], []
        self.node_count = 0

    def add(self, impurity, n_samples, value):
        nid = self.node_count
        self.node_count += 1
        self.children_left.append(TREE_LEAF)
        self.children_right.append(TREE_LEAF)
        self.feature.append(TREE_UNDEFINED)
        self.threshold.append(TREE_UNDEFINED)
        self.impurity.append(float(impurity))
        self.n_node_samples.append(int(n_samples))
        self.value.append(value)
        return nid

    def split(self, nid, feature, threshold, left, right):
        self.children_left[nid] = left
        self.children_right[nid] = right
        self.feature[nid] = feature
        self.threshold[nid] = threshold

    def finalise(self, n_classes):
        self.children_left = np.asarray(self.children_left, dtype=np.intp)
        self.children_right = np.asarray(self.children_right, dtype=np.intp)
        self.feature = np.asarray(self.feature, dtype=np.intp)
        self.threshold = np.asarray(self.threshold, dtype=np.float64)
        self.impurity = np.asarray(self.impurity, dtype=np.float64)
        self.n_node_samples = np.asarray(self.n_node_samples, dtype=np.intp)
        self.value = np.asarray(self.value, dtype=np.float64).reshape(self.node_count, 1, n_classes)


class GiniTree:
    """CART with the gini criterion, matching sklearn's DecisionTreeClassifier for
    ``max_features=None``.  `split_filter` is a generic per-candidate veto; None means no constraint.

    `calibration_X` turns on the validation-degeneracy criterion: if either child of a candidate split
    would receive NO calibration rows, that split's information gain is set to zero -- inside the
    search, so it loses to any split that carries real gain.  With `zero_gain_is_leaf` (default True),
    a node whose every candidate is degenerate becomes a leaf, because zero information gain buys
    nothing.  Left off, this is exactly the parity builder: sklearn takes zero-gain splits and the
    paper's path must keep doing what sklearn does.

    `min_calibration_support` sets how big the hole has to be: a child receiving FEWER than this many
    calibration rows contributes nothing, so the split is credited zero gain.  1 (the default) is the
    empty-leaf rule as originally stated; 5 is the calibration floor the paper's pruning sweep uses.
    It counts rows in the child over ALL classes, not per class, which is what the wording says -- a
    leaf holding 9 rows of one class and none of another satisfies support 5."""

    def __init__(self, max_depth=None, min_samples_leaf=1, min_samples_split=2,
                 max_features=None, random_state=None, split_filter=None,
                 calibration_X=None, zero_gain_is_leaf=True, min_calibration_support=1):
        if max_features is not None:
            raise NotImplementedError(
                "max_features is not supported: sklearn draws its per-node feature subsets from an "
                "internal RNG, so a builder sampling its own way would produce a different tree "
                "while still looking correct.  The gini path of this project never sets it.")
        self.max_depth = max_depth
        self.min_samples_leaf = int(min_samples_leaf)
        self.min_samples_split = int(min_samples_split)
        self.random_state = random_state
        self.split_filter = split_filter
        self.calibration_X = None if calibration_X is None else np.ascontiguousarray(
            np.asarray(calibration_X, dtype=np.float32))
        self.zero_gain_is_leaf = bool(zero_gain_is_leaf)
        # How many calibration rows a child must receive for the split to keep its gain.  1 is the
        # empty-leaf rule -- "no validation data of any class" means a count of zero.  0 cannot mean
        # "a child needs >= 0 rows", which every split passes, so it is read as 1 rather than being
        # silently vacuous; what was understood is recorded in min_calibration_support_ and asserted by
        # a test, so the interpretation is not carried only by this comment.
        self.min_calibration_support = int(min_calibration_support)
        self.min_calibration_support_ = max(1, self.min_calibration_support)

    # -----------------------------------------------------------------------------------------
    def _gini(self, counts, n):
        """Gini impurity in sklearn's arithmetic: squares accumulated class by class, then ONE
        division by n*n, divided by n_outputs (always 1 here).  Not sum-of-(count/n)**2: that is the
        same number in exact math and a different number in float64, and it is the float64 difference
        that decides which of two equal-scoring candidates wins."""
        sq = 0.0
        for c in range(self._k):                          # same accumulation order as the C loop
            sq += float(counts[c]) * float(counts[c])
        return (1.0 - sq / (float(n) * float(n))) / 1.0

    def _children_gini(self, left_counts, l_n, right_counts, r_n):
        """Vector form of the same expression, evaluated at every candidate at once."""
        sq_l = np.zeros(l_n.shape, dtype=np.float64)
        sq_r = np.zeros(r_n.shape, dtype=np.float64)
        for c in range(self._k):
            cl, cr = left_counts[:, c], right_counts[:, c]
            sq_l = sq_l + cl * cl
            sq_r = sq_r + cr * cr
        return (1.0 - sq_l / (l_n * l_n)) / 1.0, (1.0 - sq_r / (r_n * r_n)) / 1.0

    def _best_split(self, orders, constant_features, val_orders=None):
        """orders: per-feature arrays of this node's row ids, each sorted by that feature.
        constant_features: features already known constant on this node, inherited from the parent.

        Returns (feature, threshold, left_rows, right_rows, child_constants) or None.

        Features are not visited in index order.  sklearn draws them without replacement with a
        Fisher-Yates permutation driven by our_rand_r, hoisting features it finds constant to the
        tail of the working array; the draw range at each step is therefore a function of what has
        already been drawn and found constant, and the winner of an equal-scoring pair is simply
        whichever of them the draw reached first.  There is no tie-breaking rule to imitate -- the
        tie-break IS the draw order, which is why `random_state` changes the shape of an otherwise
        deterministic tree.  Reproducing the draws is what makes a from-scratch builder comparable to
        sklearn's on ties, and it is also why the constants that get hoisted matter: a hoisted feature
        narrows every subsequent draw range, so getting the constancy test wrong perturbs the stream
        for the whole rest of the build.
        """
        n = orders[0].shape[0]
        if n < self.min_samples_split or n < 2:
            return None
        cls, p_features = self._cls, self._n_features
        rows = orders[0]
        counts = np.bincount(cls[rows], minlength=self._k).astype(np.float64)
        imp_parent = self._gini(counts, n)
        if imp_parent <= IMPROVEMENT_EPSILON:
            return None                                   # sklearn: impurity <= EPSILON -> leaf

        # ---- the visitor: splitter.features, seeded with arange, known constants swapped to front
        features = list(range(p_features))
        known = list(constant_features)
        # Three layouts were tried against sklearn (swap-to-front, swap-to-back, no swap) and gave
        # identical agreement, so this ordering is not what the remaining divergence turns on; the
        # front layout is kept because it is what the loop's invariants describe.
        for i, cf in enumerate(known):
            j = features.index(cf)
            features[i], features[j] = features[j], features[i]

        rng = self._rng
        f_i = p_features                                  # features[f_i:] have been drawn, non-constant
        n_visited = n_found = n_drawn = 0
        n_known = len(known)
        n_total = n_known                                 # known + found constants, hoisted to tail
        found_constants = []
        best = None                                       # (proxy, f, pos, imp_l, imp_r, l_n, r_n)
        max_features = p_features                         # sklearn: max_features=None means all

        while f_i > n_total and (n_visited < max_features or n_visited <= n_found + n_drawn):
            n_visited += 1
            f_j = rng.rand_int(n_drawn, f_i - n_found)
            if f_j < n_known:                             # a known constant: draw it, skip it
                features[n_drawn], features[f_j] = features[f_j], features[n_drawn]
                n_drawn += 1
                continue
            f_j += n_found
            f = features[f_j]
            order = orders[f]
            vals = self._X[order, f]

            if float(vals[-1]) <= float(vals[0]) + float(FEATURE_THRESHOLD):   # constant on this node
                features[f_j], features[n_total] = features[n_total], features[f_j]
                n_found += 1
                n_total += 1
                found_constants.append(f)
                continue

            f_i -= 1                                      # drawn, non-constant: park it at the tail
            features[f_i], features[f_j] = features[f_j], features[f_i]

            changes = np.flatnonzero(vals[1:] > vals[:-1] + FEATURE_THRESHOLD)  # float32 add, as sklearn
            if changes.size == 0:
                continue
            left_n = (changes + 1).astype(np.float64)
            ok = (left_n >= self.min_samples_leaf) & (n - left_n >= self.min_samples_leaf)
            if not ok.any():
                continue
            positions = np.flatnonzero(ok)
            split_at = changes[positions]
            cls_sorted = cls[order]
            cum = np.empty((n, self._k), dtype=np.float64)
            for c in range(self._k):
                cum[:, c] = np.cumsum(cls_sorted == c)
            l_n = left_n[positions]
            r_n = float(n) - l_n
            left_counts = cum[split_at]
            right_counts = counts[None, :] - left_counts
            imp_l, imp_r = self._children_gini(left_counts, l_n, right_counts, r_n)

            # One comparison for the whole search -- proxy, strict `>`, first maximum wins.  Not a
            # per-feature best followed by a cross-feature contest: sklearn keeps a single running
            # best across every candidate of every visited feature, so the first candidate to reach a
            # score is never displaced by a later equal one, and "who is first" is the draw order.
            proxy = -(r_n * imp_r + l_n * imp_l)
            thresholds = _midpoints(vals[split_at], vals[split_at + 1])
            if self.split_filter is not None:             # the generic veto seam
                keep = np.asarray(self.split_filter(f, order, thresholds), dtype=bool)
                proxy = np.where(keep, proxy, -np.inf)
            degenerate = None
            if val_orders is not None:
                # Validation degeneracy, as a GAIN rule rather than a veto: when a child would hold no
                # calibration rows at all, the split is credited zero information gain instead of
                # being deleted.  Zero gain is the proxy value -(n * imp_parent) -- exactly the value
                # a zero improvement corresponds to -- so degenerate candidates stay RANKABLE: they
                # lose to every candidate with real gain, and among themselves they are resolved by
                # visit order like any other tie.  Vetoing to -inf would instead make a node with only
                # degenerate splits behave as if the feature did not exist, which is a different rule
                # and would silently change which feature the node ends up on for reasons the
                # definition does not state.
                cnt_left = np.searchsorted(self._VX[val_orders[f], f], thresholds, side="right")
                V = self._n_val_node
                need = self.min_calibration_support_
                degenerate = (cnt_left < need) | (V - cnt_left < need)
                proxy = np.where(degenerate, -(float(n) * imp_parent), proxy)
                self.n_degenerate_candidates_ += int(degenerate.sum())
            j = int(np.argmax(proxy))
            if not np.isfinite(proxy[j]):
                continue
            if best is None or proxy[j] > best[0]:
                best = (float(proxy[j]), f, int(split_at[j]), float(imp_l[j]), float(imp_r[j]),
                        float(l_n[j]), float(r_n[j]),
                        False if degenerate is None else bool(degenerate[j]))

        if best is None:
            return None
        _, f, pos, imp_l, imp_r, l_j, r_j, was_degenerate = best
        improvement = ((float(n) / float(self._n_total)) *
                       (imp_parent - (r_j / float(n) * imp_r) - (l_j / float(n) * imp_l)))
        if was_degenerate:
            # The definition says the IG BECOMES zero, so the node is credited zero, not the gini gain
            # the training rows would have produced.  Recorded here rather than only at ranking time so
            # the stop rule below sees the same number the criterion used.
            improvement = 0.0
            if self.zero_gain_is_leaf:
                self.n_zero_gain_leaves_ += 1
                return None
        if improvement + IMPROVEMENT_EPSILON < 0.0:       # split.improvement + EPSILON < min_imp_dec
            return None
        order = orders[f]
        vals = self._X[order, f]
        threshold = _midpoint(vals[pos], vals[pos + 1])
        child_constants = tuple(known + found_constants)   # constant in the parent stays constant
        return f, threshold, order[:pos + 1], order[pos + 1:], child_constants

    def fit(self, X, y):
        X = np.ascontiguousarray(np.asarray(X, dtype=np.float32))
        y = np.asarray(y)
        self.classes_ = np.unique(y)
        self._k = k = int(self.classes_.size)
        self.n_classes_ = k
        self._cls = np.searchsorted(self.classes_, y).astype(np.intp)
        n, self._n_features = X.shape
        self._X = X
        self._n_total = int(n)
        # sklearn/tree/_splitter.pyx:160, in Splitter.__init__ -- drawn ONCE per tree, from the
        # legacy MT19937 RandomState, then every later draw is our_rand_r off this uint32.  A
        # RandomState(None) is genuinely unreproducible, and so is sklearn in that case.
        rs = self.random_state if isinstance(self.random_state, np.random.RandomState) \
            else np.random.RandomState(self.random_state)
        self._rng = RandR(rs.randint(0, RAND_R_MAX))
        # One global ordering per feature, then merge-partitioned down the tree.
        orders = [np.argsort(X[:, f], kind="stable") for f in range(self._n_features)]
        # Calibration rows are never fitted into the tree.  They exist so that, at each candidate
        # split, we can count how many of them WOULD land in each child -- the definition of
        # validation degeneracy is about the calibration support of the leaves, exactly what the
        # downstream pruner collapses on, so this criterion is aiming at the same quantity.
        val_orders = None
        if self.calibration_X is not None:
            if self.calibration_X.shape[1] != self._n_features:
                raise ValueError(f"calibration_X has {self.calibration_X.shape[1]} columns, X has {self._n_features}")
            self._VX = self.calibration_X
            val_orders = [np.argsort(self._VX[:, f], kind="stable") for f in range(self._n_features)]
        self.n_degenerate_candidates_ = 0
        self.n_zero_gain_leaves_ = 0
        self.tree = _NodeArrays()
        self._mark = np.full(n, -1, dtype=np.int8)
        self._grow(orders, 0, (), val_orders)
        self.tree.finalise(k)
        del self._X, self._mark
        if val_orders is not None:
            del self._VX
        return self

    def _child_orders(self, orders, left_rows, right_rows):
        self._mark[left_rows] = 0
        self._mark[right_rows] = 1
        left, right = [], []
        for f in range(self._n_features):
            arr = orders[f]
            tags = self._mark[arr]
            left.append(arr[tags == 0])
            right.append(arr[tags == 1])
        self._mark[left_rows] = -1
        self._mark[right_rows] = -1
        return left, right

    def _grow(self, orders, depth, constant_features, val_orders=None):
        cls = self._cls
        # How many calibration rows reached THIS node: the pool the children are counted against.
        self._n_val_node = 0 if val_orders is None else int(val_orders[0].shape[0])
        rows = orders[0]
        n = rows.shape[0]
        counts = np.bincount(cls[rows], minlength=self._k).astype(np.float64)
        value = counts / counts.sum()
        impurity = self._gini(counts, n)                # same arithmetic as the search
        nid = self.tree.add(impurity, n, value)

        if self.max_depth is not None and depth >= self.max_depth:
            return nid
        split = self._best_split(orders, constant_features, val_orders)
        if split is None:
            return nid
        f, threshold, left_rows, right_rows, child_constants = split
        left_orders, right_orders = self._child_orders(orders, left_rows, right_rows)
        val_left = val_right = None
        if val_orders is not None:
            # Same routing rule as the training rows (value <= threshold goes left), so the two
            # populations stay in the same tree.
            # Routing is a property of the SPLIT, not of the column being ordered: a calibration row
            # goes left iff ITS value on the chosen feature f is <= threshold, and that same partition
            # must then be applied to every feature's ordering.  Comparing each ordering against the
            # threshold on its OWN column instead -- which is what this first did -- invents a
            # different child set per column, so the counts the criterion trusted were not the
            # populations the children actually hold.  An invariant test over the fitted tree is what
            # caught it: the criterion had been letting zero-support leaves through in deep trees.
            on_left = self._VX[:, f] <= threshold
            val_left, val_right = [], []
            for g in range(self._n_features):
                keep = on_left[val_orders[g]]
                val_left.append(val_orders[g][keep])
                val_right.append(val_orders[g][~keep])
        left_id = self.tree.node_count                   # pre-order: left subtree first
        self._grow(left_orders, depth + 1, child_constants, val_left)
        right_id = self.tree.node_count
        self._grow(right_orders, depth + 1, child_constants, val_right)
        self.tree.split(nid, f, threshold, left_id, right_id)
        return nid

    # -----------------------------------------------------------------------------------------
    def apply(self, X):
        X = np.ascontiguousarray(np.asarray(X, dtype=np.float32))
        t = self.tree
        out = np.empty(X.shape[0], dtype=np.intp)
        node = np.zeros(X.shape[0], dtype=np.intp)
        active = np.ones(X.shape[0], dtype=bool)
        while active.any():
            idx = np.flatnonzero(active)
            nid = node[idx]
            leaf = t.children_left[nid] == TREE_LEAF
            if leaf.any():
                out[idx[leaf]] = nid[leaf]
                active[idx[leaf]] = False
            rest = idx[~leaf]
            if rest.size:
                nid = node[rest]
                go_left = X[rest, t.feature[nid]] <= t.threshold[nid]
                node[rest] = np.where(go_left, t.children_left[nid], t.children_right[nid])
        return out

    def get_n_leaves(self):
        t = self.tree
        return int((t.children_left != TREE_LEAF).sum())
