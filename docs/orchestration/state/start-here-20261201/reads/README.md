# Meaning reads of START_HERE.md (PR #1588)

Both reads used Gemini (`gemini-4-hydrogen-high`, through `agy -p`, read-only) on the same extract of main at
`508492669`: the files the guide names, plus `TREE-LISTING.txt` of every tracked path. The extract's sha256 list was
unchanged after each read. Each directory holds the prompt, the guide as given to the read (`input-START_HERE.md`)
and the report verbatim. The paths in them point at the reader's working copy outside the repository.

- **`read-1/`, the first draft:** VERDICT FAIL, 7 findings and 3 omissions. All ten were checked against main and
  applied in `28f3aae8`.
- **`read-2/`, the confirming read of `28f3aae8`:** VERDICT FAIL (4). It found 8 of read 1's items FIXED and 2 PARTLY
  FIXED. Its two WRONG statements are those same two items:
  - the build's checks are explained in comments beside each stage of `build_all.sh`, not only in its header;
  - only the two PET-versus-GBDT comparison figures are copied, and `make_figures.sh` makes the other PET figures.

  Both were checked against main (`make_figures.sh:87-115`, `PET_STUDY_SYNTHESIS.md:33-36`) and fixed in `32f7d8bb`.
- **`read-3/`, the narrow confirming read of `32f7d8bb`'s two changed sentences:** VERDICT PASS. Read 2's two items
  and its two WRONG statements are all FIXED.
