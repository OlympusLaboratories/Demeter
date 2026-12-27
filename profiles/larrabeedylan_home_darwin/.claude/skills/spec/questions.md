# The Question Round

The one set of rules for questioning a user before a plan or a design. `/spec`, `/refine-brief`, `/fix-freeform --spec` and `/fix-linear --spec` all read this file. It turns an unclear request into answers, and the answers into requirements somebody can check.

**The caller sets the cap**: 5 questions in a fix run, 10 in `/spec` and `/refine-brief`. A cap is a ceiling and never a target.

Sections 1 to 3 belong to the agent that investigates and drafts. Section 4 belongs to the session that talks to the user. Section 5 belongs to whoever writes the plan or the design document.

Adapted from the clarify command of GitHub's [Spec Kit](https://github.com/github/spec-kit), under the MIT license at the end of this file. Nothing here installs or needs Spec Kit.

## 1. Find the gaps

Read the code first, because a question the code answers is not a question for the user. Then hold the request against each area below, and note what is missing or can be read two ways:

- **Scope** — the goal, who it is for, and what is left out on purpose.
- **Data** — what is stored, what identifies it, the states it moves through, and how much of it there is.
- **Interaction** — the main path, and what the user sees when there is nothing, when it loads and when it fails.
- **Quality** — speed, load, recovery, security, privacy, and what gets logged.
- **Dependencies** — outside services, formats and versions, and what happens when one of them is down.
- **Failure cases** — bad input, limits, and two writers at once.
- **Trade-offs** — a constraint nobody wrote down, or an option already ruled out.
- **Terms** — one thing with two names, or one name for two things.
- **Done** — a result nobody could check, and any vague word such as "fast" or "robust" with no number behind it.

## 2. Keep only the questions that matter

**A gap becomes a question only when a different answer would change what gets built or how it is tested.** Drop these:

- anything the code, the ticket, the request or an earlier answer already settles;
- a matter of style;
- a choice about how to build it that the user has no reason to care about. Make that choice and record it as yours.

Rank the rest by impact times uncertainty, highest first. Ask about two areas before asking twice about one. Cut the list at the caller's cap.

No gap survives this test: ask nothing, say so in one line, and go on. Never pad the list.

## 3. Draft each question

Return each draft question with these five parts:

- **Question** — one full sentence that ends in `?` and makes sense to somebody who has not seen the code. Never a topic label, and never an identifier on its own. Explain a term in the same sentence or leave it out.
- **Why it matters** — one sentence on what the answer changes.
- **Options** — two to four, each different from the others, with one line on what choosing it means. Leave out "Other": the question tool adds a free answer of its own.
- **Recommended** — one of the options, with the reason in one sentence. Weigh what the codebase already does, the risk, and the goals the user stated.
- **Skip it if** — the earlier answer that would make it pointless, when there is one.

## 4. Ask one question at a time

Only the session that talks to the user asks. A subagent never does.

- **One `AskUserQuestion` call holds one question.** Its text is the question, then the sentence on why it matters. The recommended option comes first, its label ends in `(Recommended)`, and its description carries the reason.
- **Never label an option `Approve`.** The plan gate reads that word as the approval of a plan.
- **Never announce the questions still to come**, neither their number nor their subject.
- **Write each answer down as it arrives**, where the caller says.
- **Then drop every remaining question that answer settles.**
- **An unclear answer gets the same question again, narrower.** The two together count once against the cap.

**Stop at the first of these**: the cap is reached, the user says to stop ("done", "enough", "you decide"), or no question left would change the work.

**A question left unasked is settled by its recommended answer, and recorded as the run's own choice.** The same holds when there is nobody to ask, inside a subagent or with no `AskUserQuestion` tool: ask nothing. Never present a recommended answer as something the user said. Name what stays open.

## 5. Write requirements somebody can test

- **One behaviour in each requirement**, as a sentence that is either true or false. Say what must hold, never how to build it.
- **One to four acceptance criteria under each one.** A criterion names a starting state, an action and the exact result, so that two people who run it agree on pass or fail. Where a command shows it, name the command and what it prints.
- **Replace every vague word with a number or a result somebody can see.** A number nobody knows is an open question. Never invent one.
- **Cover the failure cases the answers named**, not only the main path.
- **Every answer that changed the work shows up in a requirement.** Use one word for one thing throughout.
- **At most eight, the most important first.** More than eight means the change is more than one change.

The shape to aim for:

> **An expired token never reaches the server.**
> - With a token that expired one second ago, `get_token()` returns a new token and sends one refresh request.
> - With a refresh that answers `401`, `get_token()` raises `AuthError` and sends no second request.

## License

Sections 1 to 5 are adapted from Spec Kit, which carries this notice:

```text
MIT License

Copyright GitHub, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
