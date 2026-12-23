# Editorial accessibility, narrative and audience fit

Use this audit in every review mode before a submission recommendation. The question for the handling editor is whether the intended readers can understand the contribution well enough to evaluate it. Record what a reader can recover from the submitted text. Keep the reviewer's own technical reconstruction in the correctness audit.

## Follow the reader from title to discussion

Name the venue's readership and the background it is reasonable to assume. For an unspecified venue, use the paper's stated field and article type and label that assumption. On a first pass read the title, abstract and introduction in order. Write down the reader's answers and first point of confusion before looking at the proofs. Then follow the main results, examples, captions and discussion. Record where an unanswered question is first resolved and whether the reader needed the answer earlier. Cite a section and paragraph opening, result label, page or caption for each material finding.

### Problem, motivation and contributions

- From the abstract, express the task in familiar field language. What object, decision or phenomenon is at issue? What obstacle made it worth studying? What changes under the paper's assumptions? Flag an abstract whose answer requires looking up the paper's own terminology.
- In the introduction, locate the concrete setting, the limitation of the closest approach, the question that follows, the guiding idea and the qualified answer. For a decision problem, identify what is given and what must be decided. For other article types, use the analogous research question and evidence.
- Make a contribution map with one row per principal claim. Trace the abstract's promise, the introduction's prose claim and the supporting result or experiment. Record the scope and payoff of each. Identify promises with no support, important results with no introduction and assumptions dropped in paraphrase. A theorem number alone gives the reader no claim to follow.

### Concepts before first reliance

For each term needed to understand a central claim, locate its first consequential use and the earliest reader-facing explanation. Ask what it refers to, why the reader needs it here, and how to recognize an instance. An intuitive account may precede the formal definition. Check their agreement. If a term appears in the abstract, check what that abstract lets a reader infer on its own.

Choose terms that carry the main argument. For example, when a study reports “coverage”, ask which population is counted, what qualifies as covered, when it was observed and who was excluded. Locate each answer in the text and flag missing definitions.

### Ideas, theorem density and illustrations

Trace the route through the main text with theorem and proof blocks provisionally skipped. For each principal result, find prose that explains the question, the answer in its stated regime, the organizing idea behind the argument, and the consequence that takes the reader to the next result. Check the prose against the formal claim for lost hypotheses, reversed implications and stronger conclusions. For empirical or computational work, apply the same test around methods, experiments and results.

Identify the longest or most consequential stretch of formal material where a reader loses that route. Give the start and end locations and the missing inference. A proof-dense paper can sustain an accessible narrative through section openings, proof sketches, discussion and transitions. Use the actual reading experience to judge the balance. Neither theorem counts nor a prose percentage decides the outcome.

Where a definition, mechanism or comparison is hard to picture, try the smallest faithful worked example, diagram or table. Specify its location, input or setup, what the reader follows and the takeaway. For an existing figure, test whether its caption and surrounding text explain the distinction it illustrates. When the prose already does the work, record which passage suffices. An illustration has value when it resolves a particular reading obstacle.

### Relationships, significance and prior work

For each main result, explain its role in the overall answer. Does it supply a prerequisite, extend an earlier case, show a limitation, or give an independent application? Locate the transition that tells the reader this. For independent results, identify the shared question without inventing a logical dependency. Use the prior-art audit to check how the nearest cited result differs in assumptions, conclusion or regime. Locate the manuscript's own explanation of what can now be done or understood, why the difference matters to this readership and where it stops applying.

## Two readability passes and an editorial decision

Use two distinct reader perspectives. Label them as simulations. From each perspective, set the text aside after reading and reconstruct the **problem, motivation, central concepts, main idea, qualified result, and significance relative to prior work**. Briefly give the actual retelling, cite the passages that support it, and identify the first question the reader had to guess. A gap may emerge at different places for the two readers.

| Reader | What to test |
|---|---|
| Field specialist familiar with the subfield | Can the specialist explain why the argument works, which assumptions matter, how the results relate, and what advances beyond the closest result? |
| Intended journal reader outside the narrow subfield | Can a reader with ordinary field background reconstruct the question, key terms, idea and payoff from the exposition before having to decipher proofs? |

Write a short simulated handling-editor note **on presentation before external review**. Give the disposition, the decisive manuscript evidence, and what revision would change the disposition. Apply one editorial status:

- **PASS** — Both specialist and neighboring readers can reconstruct the central narrative with appropriate precision for their background. Record any local improvements. Require a third, non-specialist reader to recover the question and stakes. Inspect a nontrivial interior argument and give the locations. Only then proceed to the other submission criteria.
- **BLOCKED** — A material exposition failure prevents reconstruction. In particular, a manuscript consisting predominantly of theorem–proof blocks without an accessible narrative is **NOT READY** regardless of technical correctness. Simulate a presentation-based desk rejection, identify the specific barriers as P1, and require revision before recommending submission.
- **INSUFFICIENT MATERIAL** — The supplied portions do not establish a pass or a failure. Name the missing text and withhold a submission-ready verdict. A documented failure in supplied material may already support BLOCKED. Revisit unresolved judgments on the revised, complete manuscript.

Passing this audit does not establish technical correctness, novelty or overall readiness. Report any simulated peer reviews separately. An actual letter inviting consideration as a new submission describes a possible next step after revision. Preserve that distinction from an invitation to revise an active submission.

## Turn a barrier into a verifiable rewrite

For every blocker, give its manuscript location, the reader's unanswered question, the edit and placement, and an observable retest. Supply source-grounded sample prose for the most consequential passage. Where the author's intended definition or result is unknown, give a fill-in outline and name the missing fact. Preserve hypotheses, limitations and the direction of each implication.

For example, if the introduction jumps from the problem name to “Theorem 2 follows from Theorem 1,” request a paragraph immediately before Theorem 2. Have the author explain what Theorem 1 makes possible, what obstacle remains, and which step in Theorem 2 resolves it under which assumption. On rereading, the adjacent-field reader should be able to answer “Why is a second result needed?” and the specialist should be able to point to the precise hypothesis the bridge uses.

Use the [pre-submission checklist](review-checklist.md) on the supplied text. Start both reader passes afresh and cite the observed passages. A separate coordinator can compare the results with earlier retest criteria. Calibrate the adjacent reader to the actual journal audience. A specialist journal can value a clear, well-supported result for a narrow community.
