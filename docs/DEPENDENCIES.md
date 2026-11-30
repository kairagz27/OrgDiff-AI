# Dependency selection

Research date: 3 November 2026. The repository was empty at the start of the audit, so there was no existing parser or matcher to extend. The installed skill catalog and available MCP tool catalog were inspected. Document connectors are unnecessary for a local file ingestion product; document text stays on the machine. No external model or managed vector database is needed for the baseline.

| Need | Decision | Why |
| --- | --- | --- |
| PDF text | Adopt PyMuPDF | Page-level text extraction preserves an honest page reference; request reading-order sorting. Image-only pages require OCR and are reported as unsupported rather than filled in. |
| Word documents | Adopt python-docx | Reads ordinary paragraphs and tables without executing Word or macros. |
| Spreadsheets | Adopt openpyxl | Read-only traversal bounds memory use; cell values are read without evaluating formulas or macros. |
| Tabular and structured input | Standard-library csv/json | These formats do not need an extra document framework. |
| Lexical matching | Adopt scikit-learn TF-IDF and cosine similarity | A reproducible, inspectable baseline; character n-grams tolerate inflection and small spelling changes without a model download. |
| Typed extraction | Adopt Pydantic | Rejects invalid structures and makes relationships and evidence checks explicit. |

Heavier document orchestration frameworks, automatic OCR downloads, sentence-transformer downloads, and generative-model embeddings are not part of this MVP. TF-IDF does not translate RU/KK/EN synonyms, so cross-language equivalence remains a documented limitation and a target for local Qwen adjudication.

OrgDiff AI's original project files are licensed under
[AGPL-3.0-only](../LICENSE). The PDF reader uses PyMuPDF, which Artifex offers
under AGPL v3 or a commercial license. Each upstream dependency retains its
own terms. python-docx and openpyxl use MIT, scikit-learn uses BSD, and the
Inter and Lora fonts provided by Fontsource use the SIL Open Font License.
Separately installed model weights and inference runtimes have their own
licenses. The source release includes neither model weights nor vendored dependencies.

Primary sources consulted:

- [scikit-learn TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn cosine similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.pairwise.cosine_similarity.html)
- [PyMuPDF text recipes](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [PyMuPDF package and license](https://pypi.org/project/pymupdf/)
- [python-docx document API](https://python-docx.readthedocs.io/en/latest/api/document.html)
- [python-docx package](https://pypi.org/project/python-docx/)
- [openpyxl optimized modes](https://openpyxl.readthedocs.io/en/stable/optimized.html)

The research checked official documentation and PyPI package pages. It did not conduct a comprehensive GitHub ecosystem or vulnerability audit.
