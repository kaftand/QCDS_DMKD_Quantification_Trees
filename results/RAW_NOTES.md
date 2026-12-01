# What is in results/ here

`raw/` — the eight experiment arms this paper's numbers come from — is **not part of the git
repository**, at no revision: the measurements are 1.3 GB of rows that a repository of code
should not carry, so no commit of this history ever contained one.  They reach a reader through
the plain deposit archive (README, "Getting the measurements"); `MANIFEST.raw.sha256` in that
archive checksums each row file, and each arm's git sha, environment hash and job arrays are in
PROVENANCE.md, with the 22 working directories deliberately left out named there too.  If
`raw/` is present in your checkout it came from that archive, not from git — `git log -- raw`
is empty and always will be.  `README.md` beside this file is the working repository's own
report index, kept because a test asserts its shape; it describes analyses of runs that are not
in this release.  `_scratch/` is where the pipeline writes (cells, rank tables, cached arm reads,
matplotlib config, the png rasters used for pixel comparison); reproduce.py regenerates it and
the deposit manifest skips it.  `provenance/` holds the reports the shipped arms cite — they
cite the working path under `_scratch/`, which is where these files came from.
