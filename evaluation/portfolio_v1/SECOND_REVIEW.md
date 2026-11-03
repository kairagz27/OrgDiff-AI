# Pre-benchmark second label review

Date: 2026-11-03. Reviewer: a separate AI agent assigned to the frontend release review.

## Scope and independence boundary

Read all 96 text pairs, their proposed labels/rationales, and `DATASET_CARD.md` before the first benchmark. No algorithm predictions, evaluation outputs or scores were inspected, and no matcher, prompt, threshold or model setting was changed as part of this review. The reviewer had previously inspected production interfaces and portions of implementation while integrating the frontend; this is disclosed process separation from predictions, **not** a blind external or human annotation study. Kazakh observations are an AI language review, not native-speaker certification.

The annotation guide is explicit: full action/object/scope equivalence; compatible partial overlap is negative; required-versus-forbidden actions under the same condition conflict; genuinely underspecified scope remains null. Within that policy, all 96 pairs were semantically read. Structural inspection found 96 unique IDs, 24 families, four categories of 24 each, and no family crossing development/test.

## Finding requiring pre-seal clarification

`f24_game_moderation_e` uses English “mute account U” versus Russian disabling the account's chat. In a game, account muting can refer to voice, text or both. The rationale defines muting as chat, but rationales must not be sent to the decision model; the input sentence should carry that scope itself.

`f24_game_moderation_c` likewise requires keeping the account muted versus keeping its chat enabled. A voice-only mute could coexist with enabled text chat, so the intended contradiction needs an explicit channel.

Recommendation to the dataset author, before the first benchmark and reseal: specify **text chat** in these English inputs, with consistent terminology across that family if desired. Proposed gold labels need not change once the intended channel is explicit. This reviewer has not edited `cases.json`.

## Other observations and limits

No other definite mislabeled pair was identified under the stated policy. In particular, `f06_aquarium_quarantine_n` has different holding periods but no explicit exact upper bound or prohibition of longer retention, so non-equivalence without an asserted conflict is defensible. Partial-action pairs such as close-and-check versus close-only are correctly separated from full equivalence by the guide. Actor/team changes do not become ownership conflicts automatically.

The set is deliberately patterned: each family supplies one row per category, and ambiguity often appears as missing scope. It assesses a synthetic challenge rather than the natural distribution of organizational documents. All cross-language families lie in test, and language subgroup denominators are small; the card already discloses these limits. No production accuracy or calibrated confidence follows from this review.

## Disposition

Resolved before the first benchmark. The release coordinator clarified the English text-chat channel in `f24_game_moderation_e` and `f24_game_moderation_c`; gold labels stayed unchanged. The reviewer checked both corrected input sentences and their labels without inspecting predictions. Dataset version **1.0.1** was resealed at SHA256 `cad0f5cf91fe0cd2ef78a20cb2991b674546021f2000b9e23d75899df291238f`; the coordinator's `label_review.json` records the original seal, correction and reseal timing. This text clarification must remain disclosed as pre-benchmark label review, not hidden as if the original wording had been unambiguous.
