# -- frozen port -------------------------------------------------------------------
# Ported from upstream `new_experiment/impl/tree.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (== HEAD, mtime 2026-06-13T06:07:10+00:00)
# Upstream sha256: cb935596bb181a358dbc2595e104b82131aa98626816a9890b9958d3929f4e1f
# Ported   sha256: cb935596bb181a358dbc2595e104b82131aa98626816a9890b9958d3929f4e1f
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
from sklearn.tree import DecisionTreeClassifier
from sklearn.base import BaseEstimator
import numpy as np


class ClassificationTree:
    """Thin wrapper around sklearn DecisionTreeClassifier providing
    the minimal API required by the experiment specs.
    """

    def __init__(self, max_depth=None, min_samples_leaf=1, criterion='gini', random_state=None):
        self.max_depth = max_depth
        self.min_leaf_size = min_samples_leaf
        self.criterion = criterion
        self.random_state = random_state
        self.tree_ = DecisionTreeClassifier(
            criterion=self.criterion,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_leaf_size,
            random_state=self.random_state,
        )

    def fit(self, X, y):
        self.tree_.fit(X, y)
        self.classes_ = getattr(self.tree_, "classes_")
        self.n_classes_ = len(self.classes_)
        try:
            self.n_leaves_ = self.tree_.get_n_leaves()
        except Exception:
            # fallback to counting unique leaf indices on training data
            self.n_leaves_ = len(np.unique(self.tree_.apply(X)))
        return self

    def get_leaf_indices(self, X):
        """Return the tree node id (leaf id) for each sample in X."""
        return self.tree_.apply(X)

import numpy as np
from copy import deepcopy

import numpy as np
from copy import deepcopy
from abc import ABC, abstractmethod


# ======================================================================
# Tree adapter protocol
# ======================================================================
class PrunableTreeAdapter(ABC):
    """
    Minimal interface a tree must support to be prunable by
    CalibrationSupportPrunedTree.

    Internally we represent every node by a stable, hashable `node_id`.
    For sklearn trees this is the integer node index in `tree_`'s arrays.
    For dict trees this is the Python `id()` of the node dict (since the
    dicts themselves are mutable and not hashable, but their identities
    are stable for the lifetime of the tree).

    Implementations must provide:
      - root_id(): the id of the root node.
      - children(node_id): (left_id, right_id) or None for leaves.
      - is_original_leaf(node_id): True iff this node was a leaf before
        any pruning.
      - iter_nodes_bottom_up(): yield every node id in an order such that
        every node appears after both its children.
      - apply(X): return an array of leaf node ids, one per row of X,
        using the CURRENT (possibly pruned) tree state.
      - predict_proba(X): return per-row training-data posteriors using
        the CURRENT (possibly pruned) tree state. Must reflect prunings.
      - collapse_to_leaf(node_id): mutate the tree so that this node
        becomes a leaf, discarding its descendants. After this call,
        is_original_leaf(node_id) may still return False (it remembers
        the pre-pruning structure), but children(node_id) returns None
        and apply() routes appropriately.
    """

    @abstractmethod
    def root_id(self): ...
    @abstractmethod
    def children(self, node_id): ...
    @abstractmethod
    def is_original_leaf(self, node_id): ...
    @abstractmethod
    def iter_nodes_bottom_up(self): ...
    @abstractmethod
    def apply(self, X): ...
    @abstractmethod
    def predict_proba(self, X): ...
    @abstractmethod
    def collapse_to_leaf(self, node_id): ...


# ======================================================================
# Adapter 1: sklearn-backed trees
# (DecisionTreeClassifier or any wrapper exposing one at .tree_)
# ======================================================================
class SklearnTreeAdapter(PrunableTreeAdapter):
    _TREE_LEAF = -1

    def __init__(self, tree_like):
        from sklearn.tree import DecisionTreeClassifier
        if isinstance(tree_like, DecisionTreeClassifier):
            self.clf = tree_like
        else:
            inner = getattr(tree_like, "tree_", None)
            if isinstance(inner, DecisionTreeClassifier):
                self.clf = inner
            else:
                raise TypeError(
                    f"SklearnTreeAdapter expected a DecisionTreeClassifier "
                    f"or a wrapper exposing one at `.tree_`; got "
                    f"{type(tree_like).__name__}."
                )
        self._t = self.clf.tree_
        # Snapshot of which nodes were leaves BEFORE any pruning. Critical
        # because collapse_to_leaf() mutates children_left/children_right.
        self._original_leaf_mask = (
            np.asarray(self._t.children_left) == self._TREE_LEAF
        ).copy()

    def root_id(self):
        return 0

    def children(self, node_id):
        lc = self._t.children_left[node_id]
        rc = self._t.children_right[node_id]
        if lc == self._TREE_LEAF:
            return None
        return (int(lc), int(rc))

    def is_original_leaf(self, node_id):
        return bool(self._original_leaf_mask[node_id])

    def iter_nodes_bottom_up(self):
        # In sklearn trees, parents always have smaller indices than
        # children, so reverse iteration is a valid bottom-up order even
        # over the *original* (pre-pruning) structure.
        return range(self._t.node_count - 1, -1, -1)

    def apply(self, X):
        return self.clf.apply(X)

    def predict_proba(self, X):
        return self.clf.predict_proba(X)

    def collapse_to_leaf(self, node_id):
        # Zero out children. sklearn's apply()/predict_proba() will then
        # treat node_id as a leaf and return tree_.value[node_id], which
        # already holds the cumulative training-data posterior for the
        # subtree (this is how sklearn populates `value` during fit).
        self._t.children_left[node_id] = self._TREE_LEAF
        self._t.children_right[node_id] = self._TREE_LEAF


# ======================================================================
# Adapter 2: dict-backed trees
# (QuantificationErrorBalancingTree, ClassificationQuantificationBalancingTree)
# ======================================================================
class DictTreeAdapter(PrunableTreeAdapter):
    """
    Adapter for the QE/QCQB-style trees whose nodes are dicts with keys:
        'is_leaf', 'left', 'right', 'feature', 'threshold', 'n',
        'prediction', '_leaf_id'

    To support predict_proba on merged leaves, we attach an extra field
    during construction:
        'training_class_counts' : np.ndarray of shape (n_classes,)
    These are filled in bottom-up so that an internal node's counts equal
    the sum of its descendant leaves' counts -- mirroring sklearn's
    `value` invariant. After collapse_to_leaf(), predict_proba returns
    the merged-leaf posterior for free.

    If X_train/y_train are passed to __init__, exact per-leaf training
    counts are computed by routing the training data through the tree.
    Otherwise, a one-hot fallback is used (lossy: only the majority class
    of each leaf is represented). Always pass X_train/y_train when
    available.
    """

    def __init__(self, wrapper, X_train=None, y_train=None):
        if not hasattr(wrapper, "tree_") or not hasattr(wrapper, "classes_"):
            raise TypeError(
                f"DictTreeAdapter expected an object with `.tree_` (dict) "
                f"and `.classes_`; got {type(wrapper).__name__}."
            )
        self.wrapper = wrapper
        self.classes_ = np.asarray(wrapper.classes_)
        self._n_classes = len(self.classes_)
        self._root = wrapper.tree_

        # Build id-keyed registry: id(node_dict) -> node_dict.
        self._registry = {}
        self._original_leaf_ids = set()
        self._parent = {}
        self._depth = {}
        self._index_tree(self._root, parent=None, depth=0)

        # Bottom-up iteration order, computed once.
        self._bottom_up_order = self._compute_bottom_up_order()

        # Initialize training_class_counts to zeros everywhere; will be
        # populated below.
        for nid in self._registry:
            self._registry[nid]['training_class_counts'] = np.zeros(
                self._n_classes, dtype=float
            )

        self._leaf_ids_dirty = False

        if X_train is not None and y_train is not None:
            self.populate_from_training_data(X_train, y_train)
        else:
            self._populate_training_counts_fallback()

    # ---- Indexing & bottom-up order ------------------------------------
    def _index_tree(self, node, parent, depth):
        nid = id(node)
        self._registry[nid] = node
        self._depth[nid] = depth
        if parent is not None:
            self._parent[nid] = id(parent)
        if node['is_leaf']:
            self._original_leaf_ids.add(nid)
            return
        self._index_tree(node['left'], node, depth + 1)
        self._index_tree(node['right'], node, depth + 1)

    def _compute_bottom_up_order(self):
        order = []

        def post(node):
            if not node['is_leaf']:
                post(node['left'])
                post(node['right'])
            order.append(id(node))

        post(self._root)
        return order

    # ---- Training-count population -------------------------------------
    def _populate_training_counts_fallback(self):
        """
        One-hot fallback when training data is unavailable. Lossy:
        only the majority class of each original leaf is represented.
        """
        for nid in self._bottom_up_order:
            node = self._registry[nid]
            if node['is_leaf']:
                counts = np.zeros(self._n_classes, dtype=float)
                pred_idx = int(np.where(self.classes_ == node['prediction'])[0][0])
                counts[pred_idx] = node['n']
                node['training_class_counts'] = counts
            else:
                node['training_class_counts'] = (
                    node['left']['training_class_counts']
                    + node['right']['training_class_counts']
                )

    def populate_from_training_data(self, X_train, y_train):
        """
        Compute exact per-leaf training counts and aggregate bottom-up.
        Loud-fails if no samples can be assigned (catches silent
        type-mismatch bugs).
        """
        X_train = np.asarray(X_train, dtype=np.float64)
        y_train = np.asarray(y_train)

        # 1. Get leaf assignments via the wrapper (must be called BEFORE
        # any pruning -- the registry hasn't been mutated yet at this
        # point in __init__).
        self._refresh_leaf_ids_if_dirty()
        leaf_assignments = self.wrapper.get_leaf_indices(X_train)

        # 2. Build leaf_id -> node_id by walking the live tree from root.
        leafid_to_nodeid = {}

        def walk(node):
            if node['is_leaf']:
                leafid_to_nodeid[int(node['_leaf_id'])] = id(node)
            else:
                walk(node['left'])
                walk(node['right'])

        walk(self._root)

        # 3. Robust class-key map (handles numpy scalars vs python ints).
        try:
            class_keys = [int(c) for c in self.classes_]
            class_to_index = {c: i for i, c in enumerate(class_keys)}
            coerce_label = int
        except (TypeError, ValueError):
            class_to_index = {c: i for i, c in enumerate(self.classes_)}
            coerce_label = lambda x: x

        # 4. Zero ALL nodes' counts, then accumulate at current leaves.
        for nid in self._registry:
            self._registry[nid]['training_class_counts'] = np.zeros(
                self._n_classes, dtype=float
            )

        n_assigned = 0
        n_skipped_leaf = 0
        n_skipped_class = 0
        for lid, label in zip(leaf_assignments, y_train):
            nid = leafid_to_nodeid.get(int(lid))
            if nid is None:
                n_skipped_leaf += 1
                continue
            ci = class_to_index.get(coerce_label(label))
            if ci is None:
                n_skipped_class += 1
                continue
            self._registry[nid]['training_class_counts'][ci] += 1
            n_assigned += 1

        if n_assigned == 0 and len(y_train) > 0:
            raise RuntimeError(
                f"populate_from_training_data assigned 0 of {len(y_train)} "
                f"training samples to leaves. n_skipped_leaf={n_skipped_leaf}, "
                f"n_skipped_class={n_skipped_class}. "
                f"classes_ dtype={self.classes_.dtype}, "
                f"y_train dtype={y_train.dtype}, "
                f"sample classes_ values={list(self.classes_[:5])}, "
                f"sample y_train values={list(y_train[:5])}, "
                f"sample leaf_assignments={list(leaf_assignments[:5])}, "
                f"available leaf_ids={sorted(leafid_to_nodeid.keys())[:10]}..."
            )

        # 5. Re-aggregate internal nodes bottom-up.
        for nid in self._bottom_up_order:
            node = self._registry[nid]
            if not node['is_leaf']:
                node['training_class_counts'] = (
                    node['left']['training_class_counts']
                    + node['right']['training_class_counts']
                )

    # ---- PrunableTreeAdapter interface ---------------------------------
    def root_id(self):
        return id(self._root)

    def children(self, node_id):
        node = self._registry[node_id]
        if node['is_leaf']:
            return None
        return (id(node['left']), id(node['right']))

    def is_original_leaf(self, node_id):
        return node_id in self._original_leaf_ids

    def iter_nodes_bottom_up(self):
        return iter(self._bottom_up_order)

    def apply(self, X):
        self._refresh_leaf_ids_if_dirty()
        return self.wrapper.get_leaf_indices(X)

    def predict_proba(self, X):
        """
        Training-data posteriors P(y | leaf) per current leaf, derived from
        each leaf's training_class_counts vector.
        """
        self._refresh_leaf_ids_if_dirty()
        X = np.asarray(X, dtype=np.float64)
        leaf_ids = self.wrapper.get_leaf_indices(X)

        # Build leaf_id -> normalized posterior by walking the live tree
        # from the root. This excludes orphaned descendants of collapsed
        # subtrees, which remain in self._registry but are unreachable.
        posteriors = {}

        def walk(node):
            if node['is_leaf']:
                counts = node['training_class_counts']
                total = counts.sum()
                if total > 0:
                    posteriors[int(node['_leaf_id'])] = counts / total
                else:
                    posteriors[int(node['_leaf_id'])] = (
                        np.ones(self._n_classes) / self._n_classes
                    )
                return
            walk(node['left'])
            walk(node['right'])

        walk(self._root)

        proba = np.empty((len(leaf_ids), self._n_classes), dtype=float)
        for k, lid in enumerate(leaf_ids):
            proba[k] = posteriors[int(lid)]
        return proba

    def collapse_to_leaf(self, node_id):
        node = self._registry[node_id]
        if node['is_leaf']:
            return  # already a leaf
        # Mutate the dict in place. training_class_counts is already
        # correct because it was aggregated bottom-up.
        node['is_leaf'] = True
        node['left'] = None
        node['right'] = None
        node.pop('feature', None)
        node.pop('threshold', None)
        self._leaf_ids_dirty = True

    # ---- Leaf id maintenance -------------------------------------------
    def _refresh_leaf_ids_if_dirty(self):
        if not self._leaf_ids_dirty:
            return

        # First, invalidate _leaf_id on every node in the registry. Only
        # reachable leaves will have it re-assigned by the walk below;
        # this ensures orphaned descendants of collapsed subtrees can't
        # accidentally be picked up via stale ids.
        for node in self._registry.values():
            node.pop('_leaf_id', None)

        next_id = [0]

        def assign(node):
            if node['is_leaf']:
                node['_leaf_id'] = next_id[0]
                next_id[0] += 1
                return
            assign(node['left'])
            assign(node['right'])

        assign(self._root)
        self.wrapper.n_leaves_ = next_id[0]
        self._leaf_ids_dirty = False

# ======================================================================
# Dispatch helper
# ======================================================================
def _make_adapter(tree_like, X_train=None, y_train=None):
    from sklearn.tree import DecisionTreeClassifier
    if isinstance(tree_like, DecisionTreeClassifier):
        return SklearnTreeAdapter(tree_like)
    inner = getattr(tree_like, "tree_", None)
    if isinstance(inner, DecisionTreeClassifier):
        return SklearnTreeAdapter(tree_like)
    if isinstance(inner, dict) and 'is_leaf' in inner:
        return DictTreeAdapter(tree_like, X_train=X_train, y_train=y_train)
    raise TypeError(
        f"No adapter available for {type(tree_like).__name__}. "
        f"Expected a sklearn DecisionTreeClassifier (or a wrapper around "
        f"one), or a dict-tree wrapper exposing `.tree_` as a dict with "
        f"'is_leaf' key and `.classes_`."
    )


# ======================================================================
# CalibrationSupportPrunedTree, rewritten against the adapter protocol
# ======================================================================
class CalibrationSupportPrunedTree(BaseEstimator):
    """
    Calibration-support pruning, tree-type-agnostic.

    Accepts any of:
      - sklearn.tree.DecisionTreeClassifier
      - a wrapper exposing one at `.tree_` (e.g. ClassificationTree)
      - a dict-tree wrapper such as QuantificationErrorBalancingTree or
        ClassificationQuantificationBalancingTree

    The pruning logic is identical across tree types: a node becomes a
    pruned leaf iff every original leaf in its subtree has at least
    `min_samples_per_leaf` calibration samples. Internally, we delegate
    structural operations (apply, collapse, etc.) to a per-tree adapter.

    Calibration-side estimates (response matrix, leaf posteriors, etc.)
    are derived from the calibration labels aggregated per pruned leaf
    during construction, exactly as before.
    """

    def __init__(self, tree, X_cal, y_cal,
                 min_samples_per_leaf=1, n_classes=None,
                 keep_original=True,
                 X_train=None, y_train=None):
        # Step 0: snapshot calibration leaf assignments BEFORE mutation.
        leaf_ids_cal = tree.apply(X_cal) if hasattr(tree, "apply") \
                       else tree.get_leaf_indices(X_cal)
        y_cal = np.asarray(y_cal)
        if len(leaf_ids_cal) != len(y_cal):
            raise ValueError(
                f"X_cal and y_cal must have the same length; got "
                f"{len(leaf_ids_cal)} and {len(y_cal)}."
            )

        if keep_original:
            self.original_tree_ = deepcopy(tree)
        self.tree = tree
        self.adapter = _make_adapter(tree, X_train=X_train, y_train=y_train)
        self.classes_ = sorted(np.unique(y_train))
        # If the tree is dict-backed, give it accurate per-leaf training
        # counts (otherwise predict_proba on merged leaves will reflect
        # only majority-class info).
        if isinstance(self.adapter, DictTreeAdapter) \
                and X_train is not None and y_train is not None:
            self.adapter.populate_from_training_data(X_train, y_train)

        self.n_classes_ = (n_classes if n_classes is not None
                           else len(np.unique(y_cal)))
        self.min_samples_per_leaf = int(min_samples_per_leaf)

        # Step 1: aggregate calibration labels per ORIGINAL leaf.
        # We need a mapping from the leaf-id space the adapter exposes
        # (sklearn node index, or DictTreeAdapter's contiguous leaf id)
        # into the adapter's internal node_id space. The cleanest unified
        # way is: `apply()` is what produces the ids in leaf_ids_cal, so
        # we build a leafid->node_id map by running apply() on a probe
        # set... but actually we can do better. Both adapters guarantee:
        #   - For SklearnTreeAdapter, apply() returns node indices
        #     directly, which ARE node_ids.
        #   - For DictTreeAdapter, apply() returns _leaf_id integers,
        #     which we need to translate via the registry.
        leafid_to_nodeid = self._build_leafid_to_nodeid()
        original_leaf_labels = {}
        for nid in self._iter_original_leaves():
            original_leaf_labels[nid] = []
        for lid, lbl in zip(leaf_ids_cal, y_cal):
            nid = leafid_to_nodeid.get(int(lid))
            if nid is not None and nid in original_leaf_labels:
                original_leaf_labels[nid].append(int(lbl))

        # Step 2: bottom-up support computation.
        subtree_cal_labels = {}
        subtree_supported = {}
        # Bottom-up: aggregate calibration labels in each subtree, and decide
        # whether each subtree (as a whole) has enough calibration support to
        # remain a bin.
        for nid in self.adapter.iter_nodes_bottom_up():
            kids = self.adapter.children(nid)
            if kids is None:  # original leaf
                labels = original_leaf_labels.get(nid, [])
                subtree_cal_labels[nid] = labels
            else:
                subtree_cal_labels[nid] = (
                    subtree_cal_labels[kids[0]] + subtree_cal_labels[kids[1]]
                )
            # A subtree is "supported" iff its TOTAL aggregated calibration
            # count meets the threshold. A leaf with too few samples is not
            # supported, but its parent's subtree (leaf + sibling) might be.
            subtree_supported[nid] = (
                len(subtree_cal_labels[nid]) >= self.min_samples_per_leaf
            )

        # Top-down: descend only when BOTH children's subtrees are individually
        # supported. Otherwise, collapse here -- merging the under-supported
        # child into its sibling under their common parent.
        pruned_frontier = []  # node_ids of roots of pruned subtrees (which become leaves)
        def descend(nid):
            kids = self.adapter.children(nid)
            if kids is None:
                pruned_frontier.append(nid)
                return
            if subtree_supported[kids[0]] and subtree_supported[kids[1]]:
                descend(kids[0])
                descend(kids[1])
            else:
                pruned_frontier.append(nid)

        descend(self.adapter.root_id())

        # Step 4: physically collapse the frontier (top-down is fine
        # because collapse_to_leaf only mutates the node's own children
        # pointers; descendants are simply orphaned).
        for nid in pruned_frontier:
            self.adapter.collapse_to_leaf(nid)

        # Step 5: store calibration-side artifacts, keyed by the leaf id
        # that apply() will return AFTER pruning.
        post_prune_leafid_to_nodeid = self._build_leafid_to_nodeid()
        nodeid_to_post_leafid = {
            nid: lid for lid, nid in post_prune_leafid_to_nodeid.items()
        }
        self._pruned_leaf_cal_labels = {}
        for nid in pruned_frontier:
            post_lid = nodeid_to_post_leafid[nid]
            self._pruned_leaf_cal_labels[int(post_lid)] = subtree_cal_labels[nid]
        self.pruned_leaf_ids_ = sorted(self._pruned_leaf_cal_labels.keys())
        self.n_leaves_retained_ = len(self.pruned_leaf_ids_)

    def fit(self, X_cal, y_cal):
        # No-op: all fitting is done in __init__. This method exists to
        # satisfy the experiment spec's requirement that pruning be
        # triggered by calling fit() on a pruner instance.
        return self
    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _iter_original_leaves(self):
        """Yield node_ids of every node that was a leaf pre-pruning."""
        for nid in self.adapter.iter_nodes_bottom_up():
            if self.adapter.is_original_leaf(nid):
                yield nid

    def _build_leafid_to_nodeid(self):
        """
        Map the integer leaf ids returned by adapter.apply(X) to internal
        node_ids. For SklearnTreeAdapter the two are identical (both are
        node indices). For DictTreeAdapter we walk the tree from the root
        so that orphaned descendants of collapsed subtrees (which remain in
        the adapter's _registry but are unreachable) are correctly excluded.
        """
        if isinstance(self.adapter, SklearnTreeAdapter):
            return {
                nid: nid
                for nid in self.adapter.iter_nodes_bottom_up()
                if self.adapter.children(nid) is None
            }
        else:  # DictTreeAdapter
            self.adapter._refresh_leaf_ids_if_dirty()
            mapping = {}

            def walk(node):
                if node['is_leaf']:
                    mapping[int(node['_leaf_id'])] = id(node)
                    return
                walk(node['left'])
                walk(node['right'])

            walk(self.adapter._root)
            return mapping

    # ------------------------------------------------------------------
    # Test-time interfaces (X-based, unchanged from the sklearn version)
    # ------------------------------------------------------------------
    def apply(self, X):
        return self.adapter.apply(X)

    def predict_proba(self, X):
        eps = 1e-3
        proba = self.adapter.predict_proba(X)
        proba = np.clip(proba, eps, 1.0 - eps * (proba.shape[1] - 1))
        proba = proba / proba.sum(axis=1, keepdims=True)
        return proba

    def predict(self, X):
        proba = self.predict_proba(X)
        class_indices = np.argmax(proba, axis=1)
        return np.array(self.classes_)[class_indices]

    # ------------------------------------------------------------------
    # Calibration-side estimates (unchanged in shape; only data source
    # is now keyed by post-pruning leaf ids)
    # ------------------------------------------------------------------
    def calibration_leaf_label_counts(self, X):
        leaf_ids = self.adapter.apply(X)
        counts = np.zeros((len(leaf_ids), self.n_classes_), dtype=np.int64)
        for k, lid in enumerate(leaf_ids):
            for lbl in self._pruned_leaf_cal_labels[int(lid)]:
                counts[k, lbl] += 1
        return counts

    def get_calibration_leaf_posteriors(self, alpha=1.0):
        denom_offset = alpha * self.n_classes_
        posteriors = {}
        for leaf_id, labels in self._pruned_leaf_cal_labels.items():
            counts = np.zeros(self.n_classes_, dtype=float)
            for lbl in labels:
                if 0 <= lbl < self.n_classes_:
                    counts[lbl] += 1.0
            posteriors[int(leaf_id)] = (
                (counts + alpha) / (counts.sum() + denom_offset)
            )
        return posteriors

    def predict_calibration_proba(self, X, alpha=1.0):
        posteriors_by_leaf = self.get_calibration_leaf_posteriors(alpha=alpha)
        leaf_ids = self.adapter.apply(X)
        proba = np.empty((len(leaf_ids), self.n_classes_), dtype=float)
        for k, lid in enumerate(leaf_ids):
            proba[k] = posteriors_by_leaf[int(lid)]
        return proba

    def get_calibration_response_matrix(self, alpha=1.0):
        leaves = self.pruned_leaf_ids_
        n_leaves = len(leaves)
        class_counts = np.zeros((n_leaves, self.n_classes_), dtype=float)
        for j, leaf_id in enumerate(leaves):
            for lbl in self._pruned_leaf_cal_labels[leaf_id]:
                if 0 <= lbl < self.n_classes_:
                    class_counts[j, lbl] += 1.0
        smoothed = class_counts + alpha
        col_sums = smoothed.sum(axis=0, keepdims=True)
        M = smoothed / col_sums
        return M, list(leaves)

# ======================================================================
# Tests
# ======================================================================
import unittest
from sklearn.tree import DecisionTreeClassifier
from sklearn.datasets import make_classification


class TestCalibrationSupportPrunedTree(unittest.TestCase):
    """
    The tests exercise the following invariants:

      (S)  Structural: every test sample lands in a leaf that survived
           pruning, and every retained leaf has >= min_samples_per_leaf
           calibration samples.
      (T)  Training-data posteriors at a merged leaf equal the normalized
           sum of the original leaves' training counts.
      (C)  Calibration-side estimates aggregate correctly: column sums of
           the response matrix equal 1, row sums of (counts + alpha) match
           the per-leaf calibration totals + alpha * n_classes.
      (E)  Edge cases: zero-calibration-sample leaves are absorbed; a
           threshold larger than the calibration set collapses to root.
      (X)  X-based inference: apply / predict_proba /
           predict_calibration_proba accept feature matrices directly and
           are internally consistent.
      (P)  Sibling pruning: pruning at a parent absorbs both children.
      (I)  Idempotence with min_samples_per_leaf=0: no pruning occurs.
    """

    def setUp(self):
        rng = np.random.RandomState(0)
        self.X, self.y = make_classification(
            n_samples=600, n_features=10, n_informative=5,
            n_redundant=0, n_classes=3, n_clusters_per_class=2,
            random_state=0,
        )
        # Train / calibration / test split
        idx = rng.permutation(len(self.X))
        self.X_train = self.X[idx[:300]]
        self.y_train = self.y[idx[:300]]
        self.X_cal = self.X[idx[300:450]]
        self.y_cal = self.y[idx[300:450]]
        self.X_test = self.X[idx[450:]]
        self.y_test = self.y[idx[450:]]
        self.tree = DecisionTreeClassifier(random_state=0).fit(
            self.X_train, self.y_train
        )
        self.n_classes = 3

    # ---- (I) idempotence -----------------------------------------------
    def test_no_pruning_when_threshold_zero(self):
        """min_samples_per_leaf=0 should leave all original leaves intact."""
        original_leaf_count = sum(
            1 for i in range(self.tree.tree_.node_count)
            if self.tree.tree_.children_left[i] == -1
        )
        pruned = CalibrationSupportPrunedTree(
            DecisionTreeClassifier(random_state=0).fit(self.X_train, self.y_train),
            self.X_cal, self.y_cal,
            min_samples_per_leaf=0, n_classes=self.n_classes,
        )
        # Every original leaf had >=0 calibration samples (trivially true),
        # so every original leaf survives. But: original leaves with zero
        # calibration samples are also "supported" under the >=0 rule,
        # so n_leaves_retained_ should equal the original leaf count.
        self.assertEqual(pruned.n_leaves_retained_, original_leaf_count)

    # ---- (S) structural invariants -------------------------------------
    def test_every_retained_leaf_has_sufficient_support(self):
        """(S) Each retained leaf has >= min_samples_per_leaf cal samples."""
        m = 10
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=m, n_classes=self.n_classes,
        )
        for lid in pruned.pruned_leaf_ids_:
            cal_count = len(pruned._pruned_leaf_cal_labels[lid])
            self.assertGreaterEqual(
                cal_count, m,
                f"Leaf {lid} has only {cal_count} calibration samples "
                f"(threshold was {m})."
            )

    def test_test_samples_only_land_in_retained_leaves(self):
        """(S) tree.apply(X_test) returns only ids in pruned_leaf_ids_."""
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        landed = set(int(x) for x in pruned.apply(self.X_test))
        retained = set(pruned.pruned_leaf_ids_)
        self.assertTrue(landed.issubset(retained))

    # ---- (T) training-data posteriors at merged leaves -----------------
    def test_training_proba_matches_sum_of_original_leaves(self):
        """
        (T) For each merged leaf, the training-data posterior at that leaf
        (as returned by predict_proba on the mutated tree) equals the
        weighted-by-count average of the original leaves' posteriors that
        it absorbed.

        Equivalently: if c_d is the original training count vector at
        descendant leaf d (recoverable as orig.value[d] * orig.n_node_samples[d]
        in old sklearn, or orig.value[d] * orig.weighted_n_node_samples[d]),
        then the merged leaf's posterior should equal
            sum_d c_d / sum_d sum_k c_d[k].

        This is the invariant that lets us avoid rewriting `value`.
        """
        tree = DecisionTreeClassifier(random_state=0).fit(
            self.X_train, self.y_train
        )
        pruned = CalibrationSupportPrunedTree(
            tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=15, n_classes=self.n_classes,
            keep_original=True,
        )
        orig = pruned.original_tree_.tree_
        mutated = pruned.tree.tree_

        def collect_descendant_leaves(root, t):
            stack, leaves = [root], []
            while stack:
                n = stack.pop()
                if t.children_left[n] == -1:
                    leaves.append(n)
                else:
                    stack.append(t.children_left[n])
                    stack.append(t.children_right[n])
            return leaves

        for merged_leaf in pruned.pruned_leaf_ids_:
            descendants = collect_descendant_leaves(merged_leaf, orig)

            # Reconstruct per-leaf training counts from the original tree.
            # In sklearn, tree_.value is normalized per node (rows sum to 1
            # for classifiers), and tree_.weighted_n_node_samples gives the
            # total weighted sample count at that node. Their product
            # recovers the per-class counts.
            expected_counts = np.zeros(self.n_classes, dtype=float)
            for d in descendants:
                d_probs = orig.value[d].ravel()  # shape (n_classes,)
                d_total = orig.weighted_n_node_samples[d]
                expected_counts += d_probs * d_total

            expected_proba = expected_counts / expected_counts.sum()

            # The mutated tree's posterior at the merged leaf is exactly
            # the (normalized) value row stored there.
            actual_proba = mutated.value[merged_leaf].ravel()

            np.testing.assert_allclose(
                actual_proba, expected_proba, atol=1e-9,
                err_msg=(
                    f"posterior mismatch at merged leaf {merged_leaf}: "
                    f"actual={actual_proba}, expected={expected_proba}"
                ),
            )

    def test_predict_proba_is_a_distribution(self):
        """(T) predict_proba rows sum to 1 and are non-negative."""
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        proba = pruned.predict_proba(self.X_test)
        self.assertEqual(proba.shape, (len(self.X_test), self.n_classes))
        np.testing.assert_allclose(proba.sum(axis=1), 1.0, atol=1e-9)
        self.assertTrue((proba >= 0).all())

    # ---- (C) calibration-side estimates --------------------------------
    def test_response_matrix_columns_sum_to_one(self):
        """(C) P(E_j | C_i): each column (cause) sums to 1."""
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        M, _ = pruned.get_calibration_response_matrix(alpha=1.0)
        self.assertEqual(M.shape, (pruned.n_leaves_retained_, self.n_classes))
        np.testing.assert_allclose(M.sum(axis=0), 1.0, atol=1e-9)
        self.assertTrue((M > 0).all())  # smoothing -> strictly positive

    def test_calibration_posteriors_are_distributions(self):
        """(C) P(y|leaf) calibration posteriors are valid distributions."""
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        posts = pruned.get_calibration_leaf_posteriors(alpha=1.0)
        self.assertEqual(set(posts.keys()), set(pruned.pruned_leaf_ids_))
        for lid, p in posts.items():
            self.assertEqual(p.shape, (self.n_classes,))
            self.assertAlmostEqual(p.sum(), 1.0, places=9)
            self.assertTrue((p > 0).all())

    def test_calibration_counts_total_matches_calibration_set(self):
        """
        (C) Summed across all retained leaves, the calibration counts
        should equal the calibration set size (since pruning preserves
        every calibration sample -- it just regroups them).
        """
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        total = sum(len(v) for v in pruned._pruned_leaf_cal_labels.values())
        self.assertEqual(total, len(self.y_cal))

    # ---- (E) edge cases ------------------------------------------------
    def test_huge_threshold_collapses_to_root(self):
        """(E) If threshold > |X_cal|, only the root survives."""
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=len(self.X_cal) + 1,
            n_classes=self.n_classes,
        )
        self.assertEqual(pruned.n_leaves_retained_, 1)
        self.assertEqual(pruned.pruned_leaf_ids_, [0])
        # All test samples land at the root.
        landed = set(int(x) for x in pruned.apply(self.X_test))
        self.assertEqual(landed, {0})

    def test_zero_cal_sample_leaves_are_absorbed(self):
        """
        (E) Original leaves that received zero calibration samples must be
        absorbed by an ancestor, not left as silent unsupported leaves.
        """
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=1, n_classes=self.n_classes,
        )
        # Every retained leaf has >=1 calibration sample.
        for lid in pruned.pruned_leaf_ids_:
            self.assertGreaterEqual(
                len(pruned._pruned_leaf_cal_labels[lid]), 1
            )
        # And every test sample lands somewhere known.
        landed = set(int(x) for x in pruned.apply(self.X_test))
        self.assertTrue(landed.issubset(set(pruned.pruned_leaf_ids_)))

    def test_mismatched_lengths_raises(self):
        """(E) X_cal and y_cal length mismatch raises ValueError."""
        with self.assertRaises(ValueError):
            CalibrationSupportPrunedTree(
                self.tree, self.X_cal, self.y_cal[:-1],
                min_samples_per_leaf=1, n_classes=self.n_classes,
            )

    # ---- (X) X-based inference consistency -----------------------------
    def test_calibration_label_counts_match_apply(self):
        """
        (X) calibration_leaf_label_counts(X) is consistent with apply(X)
        in the sense that the counts at row k equal the counts of the
        leaf that X[k] lands in.
        """
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        leaf_ids = pruned.apply(self.X_test)
        per_row_counts = pruned.calibration_leaf_label_counts(self.X_test)
        for k, lid in enumerate(leaf_ids):
            expected = np.zeros(self.n_classes, dtype=np.int64)
            for lbl in pruned._pruned_leaf_cal_labels[int(lid)]:
                expected[lbl] += 1
            np.testing.assert_array_equal(per_row_counts[k], expected)

    def test_predict_calibration_proba_matches_per_leaf_posteriors(self):
        """
        (X) predict_calibration_proba(X)[k] equals the smoothed posterior
        for the leaf X[k] lands in.
        """
        pruned = CalibrationSupportPrunedTree(
            self.tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=10, n_classes=self.n_classes,
        )
        alpha = 0.5
        leaf_ids = pruned.apply(self.X_test)
        posts = pruned.get_calibration_leaf_posteriors(alpha=alpha)
        proba = pruned.predict_calibration_proba(self.X_test, alpha=alpha)
        for k, lid in enumerate(leaf_ids):
            np.testing.assert_allclose(proba[k], posts[int(lid)])

    # ---- (P) sibling pruning -------------------------------------------
    def test_sibling_pruning_when_one_child_unsupported(self):
        """
        (P) If at least one child of a parent is unsupported, the parent
        becomes a leaf (absorbing both children). This is the structural
        property the redirection-based design lacked.

        We verify it by finding a parent in the original tree that has
        exactly one unsupported child under some threshold, and checking
        that after pruning that parent is a leaf in the mutated tree.
        """
        tree = DecisionTreeClassifier(random_state=0).fit(self.X_train, self.y_train)
        # Use a snapshot before mutation to find a candidate parent.
        snapshot = deepcopy(tree)
        leaf_ids_cal = snapshot.apply(self.X_cal)
        leaf_counts = {}
        for lid in leaf_ids_cal:
            leaf_counts[int(lid)] = leaf_counts.get(int(lid), 0) + 1

        threshold = 10
        st = snapshot.tree_
        candidate_parent = None
        for node in range(st.node_count):
            lc, rc = st.children_left[node], st.children_right[node]
            if lc == -1:
                continue
            # Both children should be original leaves for the cleanest test.
            if st.children_left[lc] != -1 or st.children_left[rc] != -1:
                continue
            l_ok = leaf_counts.get(lc, 0) >= threshold
            r_ok = leaf_counts.get(rc, 0) >= threshold
            if l_ok != r_ok:  # exactly one child unsupported
                candidate_parent = node
                break

        if candidate_parent is None:
            self.skipTest(
                "No parent with exactly one unsupported leaf child found "
                "in this tree; structural test not applicable."
            )

        pruned = CalibrationSupportPrunedTree(
            tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=threshold, n_classes=self.n_classes,
        )
        mt = pruned.tree.tree_
        self.assertEqual(
            mt.children_left[candidate_parent], -1,
            "Parent should have been collapsed into a leaf (left child)."
        )
        self.assertEqual(
            mt.children_right[candidate_parent], -1,
            "Parent should have been collapsed into a leaf (right child)."
        )
        self.assertIn(candidate_parent, pruned.pruned_leaf_ids_)


if __name__ == "__main__":
    unittest.main(argv=["", "-v"], exit=False)