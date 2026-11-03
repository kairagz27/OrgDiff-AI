# Exact-byte provenance across Git checkouts

The dataset was authored and resealed on Windows before predictions. Its published
raw-byte SHA256 is `cad0f5cf91fe0cd2ef78a20cb2991b674546021f2000b9e23d75899df291238f`.
The source files use CRLF. The initial seal commit `901b47c` inherited the repository's
general LF normalization, so its JSON content is identical but its Git-blob bytes
have SHA256 `e6ca0f5038c60cb71c2b4dfb333fadde3305336780d09cbbadd7ceb705a2668b`.

Before release, `.gitattributes` was corrected to preserve the already measured
bytes for the sealed dataset and benchmark reports. No wording, label, split or
model input changed. The release tree contains the original raw bytes matching the
seal; the initial commit remains evidence that the same JSON content existed before
prediction. Both byte identities are disclosed rather than replacing a seal after
seeing results. Clones and source archives must retain the declared raw-byte hash.
