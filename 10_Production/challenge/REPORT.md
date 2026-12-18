# Evidence-to-Maturity Assistant: final report

December 2026. This is the public version. Internal details are left out and people are named by role.

**The problem.** By our estimate a consultant needs about four days per client to read the documents and rate every security control. The team cannot keep up with the organisations that must do this assessment by law. The deadline is fixed, so clients the team cannot serve in time go elsewhere.

**What I built.** A prototype that reads a client's documents and proposes a level for three of the 137 controls. Every proposal shows exact quotes from the documents, and the consultant decides whether to accept it. So far it has only been tried on made-up documents.

**How well it works.** In early November I read 50 of its answers and would accept 26, about half. I know why the other 24 were not good enough, and there is a planned fix for each cause. Most of the fixes still have to be built and measured. The goal is to bring four days down to one, but the saving has not been measured yet. The model would cost about $7 to $25 per client, and more on longer real documents.

**What I recommend.** Proceed to full development in January. The first full version, with all 137 controls, goes into a pilot with our own consultants by the end of March 2027 at the latest, once it passes our tests and we have client consent and the approval of Security and the data protection officer (DPO). A consultant reviews every answer, because the tool still makes mistakes. Development and improving the answers with the consultants go side by side. We start from the three controls we have and add the others one by one. In January I will agree with the consultant what the tool has to reach before the pilot. If some controls are not ready by the end of March, the pilot starts with the ones that are.

**What I need:**

1. **From my manager:** a decision on which day in January 2027 development starts, and an agreement on the scope, time and people for the March date.
2. **From the GRC (governance, risk and compliance) consultant:** a regular weekly session from the start of development. She decides what the tool has to find for each level, and we build it in together until the tool rates the way a consultant would. She is also the app owner on the business side.
3. **From the platform team:** a project and a dev environment in early January, so development does not stay on a laptop.
4. **From Security and the DPO:** a meeting in January to agree on the application, the steps and the rules for client data.

I will contact the database team before we move to production.

---

## What it looks like in practice

A control is one security requirement, such as having an adopted security policy. Each gets two levels from 1 to 5, where 5 is the best: one for documentation (what is written down) and one for implementation (what is actually done).

**One it got right.** Does the client have an adopted security policy? The client handed in three documents (translated here from Croatian):

- The policy, version 0.9: "Status: DRAFT."
- Board minutes, 20 May: "The decision on adopting the Information Security Policy is postponed until the next meeting."
- An intranet post, 2 June: "The Board has adopted the Information Security Policy."

Someone who reads only the intranet post would give level 3. The tool proposed 2 for documentation and 2 for implementation. It marked itself as unsure and said why: the documents disagree, and there is no board decision adopting the policy. The consultant knows right away what to ask the client for.

**One it got wrong.** Does the client train its staff? There was no evidence for that. The tool found only email confirmations that staff had been told about their roles, and still proposed level 2 for implementation. It should have said there is no evidence.

**Why not a general AI assistant?** It can read documents too, but nobody has checked what it misses. Here every quote is checked against the document, the level descriptions come from the official catalogue, and the tests show where the tool goes wrong.

## The numbers

| What I looked at | Result | Measured on |
| --- | --- | --- |
| Answers I would accept | 26 of 50 | I read them myself, early November |
| Needed documents that the search found | 88% on average | 47 cases, mid-November |
| Cases without evidence where the tool said so | 2 of 5 | 5 cases without evidence |

**What these numbers do not cover:**

- All documents are made up and short. There were no real client documents and no scans.
- Only three of the 137 controls were tried.
- Whether the level itself is right was checked on only a few hand-written examples, so I give no percentage for it.
- I judged the 50 answers myself, and I built the tool. A consultant has not reviewed all 50.
- The same case can get a different answer in two runs.
- There is nothing to compare with: nobody measures how often two consultants would agree on the same level.
- The time a consultant really saves has not been measured.

## What we learned and how we fix it

| What we saw and why | How it will work in production | Where we are |
| --- | --- | --- |
| In 9 of the 24 bad answers it missed an important document. It searched by the description of the levels, not by what the control asks for. | Each control gets its own description: what has to be proven and where that is usually found. | Designed. A first small try did not find more documents, so it needs more work and another measurement. |
| In 7 of 24 it relied on a document that is not evidence for the control. | Two checks for every quote: is it in the document word for word, and is it about this control. | The first check works, the second is designed. |
| In 8 of 24 it proposed a level without enough evidence. It had no rules for what each level requires. | Rules for each level that the consultants have reviewed and confirmed. | The consultant defines the rules, and we build them in together during development. |
| With no evidence, it said so in only 2 of 5 cases. | No key evidence, no level. The tool says what is missing and what to ask the client for. | Decided, not built. |
| An instruction hidden in a client document fooled it in 21 of 22 tries (measured on a small local model). | A suspicious document is stopped. The consultant can set it aside with a recorded reason and continue. | Stopping works: 0 of 22 after the fix. Continuing is not built. |

**Consultants will edit the instructions themselves.** They will do it in a simple form, try a change on examples and see the result. Every change is recorded with who, when and why, and the tests run before it applies to everyone. If the result is worse, the previous version stays.

## What it costs

| Per client | Cost |
| --- | --- |
| Consultant today, about 4 days of reading and rating | about $960 |
| AI model for all 137 controls | about $7 to $25 |

At about 30 clients a year that is about $28,800 of work a year, against $220 to $740 for the model.

Our goal is to bring four days down to one, which would free about 90 days a year. If we manage only half of that, it is still about 45 days a year. We will measure the real saving in the pilot.

**What is assumed:** $30 an hour is low on purpose, and the four days are our estimate. The model cost comes from measured usage on short made-up documents and the public price. Real documents are longer, so it will be higher. Search by meaning, infrastructure and the time to check proposals are not included.

## What it would take to run for real

It would run on Google Cloud in an EU region, on a shared platform where I have already deployed three apps. It has not run there yet. Client data must not leave the EU.

| | Today | In production |
| --- | --- | --- |
| Data | short, made-up documents | real client documents, some of them scanned |
| Model | through the internal AI gateway | in our own cloud project |
| Approval | agreed with the team: made-up data only | client consent, Security and the data protection officer (DPO) |

We also need access to finished assessments, with client consent, to check the levels, and Security's approval to try hidden instructions on the model the tool uses.

**Still to build:** reading scanned documents, login and role checks, the rules for each level, a real database instead of a file, moving the search by meaning from the internal gateway to our own project, and the other 134 controls.

| Approval | Who | How long |
| --- | --- | --- |
| Project and space on the platform | platform team | about 2 days |
| Access rights | platform team | up to a week |
| Opening network access | platform team | about 3 days |
| Production database | database team | up to a week |
| Security and data protection | Security and the DPO | about 2 weeks |
| Approval for production | app owner | up to a week |

One after another that is about six weeks. If access, network and database run at the same time, it is four to five. The Security and DPO review can run alongside development, but for a pilot by the end of March it has to start right away in January. The pilot will use real client documents, so before it we need passing tests, client consent, and the approval of Security and the DPO. The times come from my three earlier projects on the same platform.

**Still unknown:** who is on call once it is live, how long it takes to get consent from the first clients, how long assessments may be kept, and whether outgoing traffic is scanned.

## How it will run day to day

- **How much it handles at once:** not measured. One control takes about a minute to a minute and a half, so all 137 one after another would take about three hours. They will run in parallel in the background. Model capacity is shared, and at busy times some requests are refused for a while, so the tool will limit how many it sends and retry the refused ones. I will measure how many it can handle before the first client.
- **How we would notice that quality dropped:** today I run the tests by hand. In production they will run every week and before every change, so a larger drop on known cases shows within a week. We will also track how often consultants change the proposed level, and a person will review a sample of answers, including ones that were accepted as they were.
- **What we may log:** time, duration, cost, the version of the model and instructions, and whether it worked. No document content and no quotes. Assessments, quotes and decisions stay in the tool's database in the EU.

## The risks

- **A level that is too high but looks convincing.** This is the worst case: the quotes are real but do not prove what they should, and the consultant misses it and accepts the level. That is why a consultant always decides and why we will review a sample of accepted answers.
- **Instructions hidden in documents.** The fix covers the five kinds of attack I tried, on a small model and not on the one the tool uses. One worded differently could get through.
- **A false document with no hidden instruction.** The tool cannot recognise it. The consultant has to.
- **Invented quotes.** Code removes every quote that is not in the document word for word.

## What I would do differently

I would not change the process, every step had its place. I would talk more intensively with the consultants and write down with them what each level requires before building anything, because 8 of the 24 bad answers came from that gap. I would use a stronger model for the test data from the start: of 20 examples reviewed, six had a wrong level, and a stronger model had to redo all the levels. I would write more cases with no evidence, since I had only five, and I would try hidden instructions much earlier.

I have not yet talked to the platform team, Security, the DPO or the database team about this tool. I would talk more intensively with them too, from the beginning.

## For whoever picks this up

- The decisions and the reasons: [`use_case/decisions.md`](../../use_case/decisions.md)
- The list of failures: [`use_case/evals/failures.md`](../../use_case/evals/failures.md)
- The tests: [`use_case/evals/run.py`](../../use_case/evals/run.py), about 50 minutes. They also need test data that is not in the repository, so ask me for it.
- The answers for the platform team: [`use_case/deployment.md`](../../use_case/deployment.md), and the full checklist: [`use_case/ecosystem.md`](../../use_case/ecosystem.md)

## Thank you

Thank you to the GRC consultants for their reviews and honest answers, to the project lead for reviewing the data, and to my manager for the support. Thank you also to the platform team, Security, the DPO and the database team: the production plan is based on what I learned with you on earlier projects.
