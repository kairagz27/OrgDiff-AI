# Junior AI/ML Engineer interview defense — OrgDiff AI

These ten questions refer to the implemented v0.1.0 system. Explain the mechanism,
show a source file or test, and identify one practical limitation in each answer.

1. **Why split ingestion, extraction, candidate matching, adjudication and verification?**
   Explain which stages are deterministic, which use classical ML and which call
   Qwen. Trace an uploaded source block into a saved finding. A local LLM does not
   remove the need for parser limits, typed interfaces or persistence.

2. **How are TF-IDF and cosine similarity calculated, and what fails across RU/KK/EN?**
   Describe TF, inverse document frequency, vector normalization and
   `cos(x,y) = x·y / (||x|| ||y||)`. The implementation mixes character and word
   n-gram similarities. Shared spelling helps morphology, but lexical similarity
   does not reliably recognize translations or action/scope differences.

3. **What do TP, FP, FN, precision, recall and F1 mean for this project?**
   Define the evaluated unit first: pair equivalence, selected retrieval target or
   organizational finding. Then use `P=TP/(TP+FP)`, `R=TP/(TP+FN)` and
   `F1=2PR/(P+R)`. Explain the explicit zero-denominator convention and why an empty
   reference set is reported as unavailable rather than 100% valid evidence.

4. **How did you prevent evaluation leakage, and what cannot be ruled out?**
   Discuss independently authored synthetic cases, family-grouped development/test
   splits, pre-prediction hashes and immutable labels. Gold labels and rationales
   never enter model prompts. Frozen-development TF-IDF is distinct from the
   application's transductive comparison of the current input documents. Model
   pretraining contamination and external human label validity remain unknown.

5. **Why can given-pair Qwen quality be better than end-to-end hybrid quality?**
   A given-pair experiment supplies the candidate. The actual matcher must retrieve
   it, respect a request cap and resolve one-to-many ownership. Explain the
   constructed retrieval probe and why its labels do not establish full-document
   extraction or organizational-diff accuracy.

6. **Why is cosine similarity or a model's `equivalent=true` not calibrated confidence?**
   Similarity measures lexical closeness; a binary model decision has no calibrated
   probability interpretation. Show the regression keeping semantic transfers
   tentative and the separate `needs_review` path. Explain the missing evidence
   required before presenting percentages as probabilities.

7. **When should an unmatched responsibility become insufficient evidence?**
   Cover incomplete documents, model uncertainty, a truncated candidate shortlist
   and an exhausted request budget. Demonstrate that these conditions do not become
   a definitive removed function. Explain why a verified complete source set still
   does not guarantee that a heuristic matcher found every semantic equivalent.

8. **What protects the system from unsafe uploads and prompt injection?**
   Describe byte, decompression, XML, worksheet-coordinate, cell and extracted-text
   limits, UUID storage paths and cleanup on failures. Documents are untrusted
   data; Qwen has no shell, file or browsing tools. Explain why an exact quote proves
   provenance but does not prove policy authority, ownership entailment or immunity
   to instructions embedded in a document.

9. **What happens if the worker crashes halfway through an analysis?**
   Explain durable job rows, atomic claims, heartbeat, expiring leases and token
   fencing before output commits. Processing is at least once, not a distributed
   exactly-once queue. The default local deployment uses one API process; explain
   the recovery delay and why FastAPI BackgroundTasks alone would not satisfy it.

10. **How would you judge whether the next change improves the product?**
    Propose a new versioned, human-reviewed multilingual dataset and a fixed
    development protocol. Compare retrieval, extraction, finding errors, abstention,
    latency and source validity separately. Preserve the current held-out report;
    do not repeatedly tune on it or hide false positives behind one aggregate F1.

Supporting material: [architecture](ARCHITECTURE.md), [learning notes](LEARNING_NOTES.md),
[evaluation](EVALUATION.md), [leakage audit](DATA_LEAKAGE_AUDIT.md),
[verification](VERIFICATION.md), and [security](SECURITY.md).
