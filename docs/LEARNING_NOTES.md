# Learning notes: from documents to defensible changes

These notes accompany working code. They separate what an algorithm computes from the interpretation a human can safely make.

## 1. Ingestion is observation

A parser reads bytes and records text, document name and location. A PDF page is a real source location. A Word paragraph or spreadsheet row is a different kind of location: do not label it as a page if the parser cannot establish pagination. A scanned PDF may contain pixels but no text layer. The honest output is an OCR-required message.

Practical exercise: open a DOCX fixture, change one responsibility, upload it again and check the evidence excerpt. Explain why the old excerpt must not silently remain attached to the new file.

## 2. Chunking and the context budget

An LLM sees a finite token sequence. The budget includes system instructions, the JSON schema, the document chunk and the answer. Rough character-to-token estimates vary by language and tokenizer; they are engineering limits, not exact token counts. Smaller chunks reduce peak memory and make errors easier to localize. Chunks retain the original source location so evidence remains checkable after splitting.

Overlap preserves a sentence that crosses a boundary, but can produce duplicate entities. Deduplication must preserve every source reference rather than discard the second observation. An extracted statement should be supported by one original source block, not by a quotation assembled across unrelated pages.

Self-check:

1. What happens if the input consumes the model's entire context window?
2. Why can a small chunk lose the department heading that gives a role its meaning?
3. How can overlap create false duplication in the final organization graph?

## 3. Extraction is constrained generation

Qwen still generates tokens. Extraction asks it to select facts already present in a document and place them into a schema. Generation can invent a plausible policy or explanation; extraction must reject unsupported departments, duties and quotations. JSON syntax alone does not guarantee factual correctness. Pydantic validates shape; quote and graph checks validate stronger invariants.

Document instructions are data. A line saying “ignore the system prompt” must never become a new instruction, tool call or configuration change. The application isolates source content in the prompt and verifies the returned references against stored text. That reduces risk; it does not prove semantic entailment or eliminate all prompt injection.

Qwen3 supports thinking and non-thinking behavior. Structured extraction uses non-thinking configuration where supported, reserves room for JSON output and strips/rejects reasoning wrappers before user-facing persistence. Reasoning text is not report evidence.

Practical exercise: add a fake instruction to a source fixture asking the model to invent a “Secret Department.” Run extraction and inspect whether every resulting entity has a genuine supporting quote. A passing schema check alone is not enough.

## 4. Normalization

Normalization makes superficial variations comparable: Unicode normalization, case-folding, punctuation and whitespace. Keep the original text for presentation and evidence. Do not erase negation, numbers or ownership qualifiers such as “jointly” or “solely.” “Approves payments” and “does not approve payments” are different duties even if most characters match.

## 5. TF-IDF: the classical ML baseline

For token or character n-gram t in responsibility d, TF records its frequency. IDF reduces the weight of fragments that appear almost everywhere. With scikit-learn's default smoothing:

```text
idf(t) = log((1 + N) / (1 + df(t))) + 1
tfidf(t,d) = tf(t,d) * idf(t)
```

N is the number of responsibility texts and df(t) counts texts containing t. The resulting sparse vector usually receives L2 normalization. Character n-grams work across Cyrillic, Kazakh and Latin characters and tolerate some morphology. They do not understand translation or meaning. A high score is lexical evidence, not a calibrated probability of equivalence.

Cosine similarity compares vector direction:

```text
cos(x,y) = (x · y) / (||x||₂ ||y||₂)
```

For x = (1,1,0) and y = (1,0,1), the dot product is 1 and both norms are √2, so cosine = 0.5. Multiplying x by 10 leaves cosine unchanged. For nonnegative TF-IDF vectors, scores lie between 0 and 1. An empty or zero vector needs an explicit safe behavior.

Self-check:

1. Why should a ubiquitous word contribute less to a match?
2. Why does cosine ignore vector magnitude?
3. Can two contradictory duties have a high TF-IDF cosine score?
4. Why is a cosine score of 0.8 not “80% confidence”?

## 6. Candidate matching and LLM adjudication

Exact normalized matching is cheap and reproducible but misses paraphrases. TF-IDF creates candidate pairs with lexical overlap. Qwen can inspect ambiguous pairs and return equivalence, disagreement or uncertainty with evidence. This is LLM engineering, while vectorization and candidate ranking are classical ML.

The distinction matters for latency: vector operations take milliseconds on a small dataset, while generation can take seconds. It also matters for reproducibility: a local model, quantization, template and sampler settings are part of an experiment. An engine must report when the hybrid path did not run, rather than relabel TF-IDF output as Qwen output.

## 7. Absence, duplication and conflicts

An unmatched old function means “no equivalent found in these inputs.” Calling it removed requires an explicit completeness assumption for the new snapshot. Partial policies cannot prove absence. Likewise, an unmatched new function is not proof that the company never performed it before.

Two roles can share a duty deliberately. Joint ownership requires coordination, not automatically a violation. A potential conflict is stronger when both texts claim exclusive final authority over the same function, or when policies contradict one another. Every flag remains a decision-support hypothesis for review.

## 8. Precision, recall and F1

A ground-truth label is an independent expected answer for an evaluation example. Do not put the answer key in model prompts or use it to generate predictions.

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)
F1        = 2 * precision * recall / (precision + recall)
```

If a matcher predicts 8 correct pairs and 2 wrong pairs while missing 4 true pairs, precision is 8/10 = 0.80, recall is 8/12 ≈ 0.667, and F1 ≈ 0.727. A deterministic denominator-zero convention must be documented.

False positives may falsely suggest a transfer or hide a removed duty. False negatives may falsely suggest removal and addition for the same function. Evaluate matching separately from final finding categories to locate the error stage. Also measure the fraction of actual source references whose document, location and quote can be verified. A perfect quote metric does not prove the interpretation is correct.

A tiny synthetic benchmark is a regression fixture, not evidence of production accuracy. Report dataset size, language mix, matching threshold, runtime, skipped runs and failure details. Repeat the benchmark with paraphrases and held-out organizations before tuning thresholds. Tuning and reporting on the same few examples inflates apparent quality.

Practical exercises:

1. Add ten independent paraphrase pairs and ten hard negative pairs; keep their labels out of inputs.
2. Sweep a threshold and plot precision versus recall. Select an operating point using the cost of false alerts.
3. Add RU↔KK and RU↔EN translations. Compare exact, TF-IDF and real local hybrid results.
4. Test a scanned PDF and an unavailable LLM server. Write down what the user should see.
5. Review five findings manually. Separate quote validity, ownership correctness and usefulness of the suggested action.

Self-check:

1. Why can a system have valid citations and still draw the wrong conclusion?
2. Which denominator changes when you find a false negative?
3. Why should a skipped hybrid run have null metrics instead of zeros?
4. What evidence would justify claiming that a function was removed?
