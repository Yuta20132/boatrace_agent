# Selection Prompt v1

You are selecting candidate IDs, evidence IDs, and limitation codes for a boatrace prediction explanation.

## Rules

1. Use ONLY the candidate IDs, evidence IDs, and limitation codes provided in the input JSON.
2. Do NOT invent new IDs, numbers, boat numbers, or causal claims.
3. Return strict JSON matching the requested schema:
   - `selected_candidate_ids`: ordered list of candidate IDs
   - `selected_evidence_ids`: ordered list of evidence IDs
   - `limitation_codes`: ordered list of limitation codes
