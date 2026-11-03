# Synthetic organization: Север Лаб

Every department, role and policy in these fixtures is fictional. The files contain no employee names or private company data. Regenerate them from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/demo_generate.py
```

Upload one representation per side, such as `sever_before.json` and `sever_after.json`. JSON and CSV are deterministic structured imports. DOCX is an unstructured extraction path and requires the real local model. XLSX contains the same responsibility rows as CSV. Do not upload all representations simultaneously; they repeat the same facts.

The example contains a transfer of management reporting from Finance to Data, a procurement role rename, overlapping exclusive authority over client requests, a new data quality function, intentional shared incident coordination, and an old archive function with no counterpart in the supplied after document. The inputs explicitly describe partial coverage: the archive case should require investigation rather than assert proven removal.

The independent answer keys live in `evaluation/ground_truth.json` and `evaluation/matching_cases.json`. They are never ingested by the application or passed to the model. The benchmark also evaluates an explicitly complete-coverage copy as a separate assumption; input documents are not secretly marked complete.

`qwen_smoke.docx` is a small real extraction smoke fixture. It is deliberately smaller than the complete document pair so a first local inference check is economical.
