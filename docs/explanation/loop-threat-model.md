---
title: "What the binding and the loop protect"
description: "What holds the required check and the agents' loop here, whom they trust, and what they do not claim."
icon: lucide/link
---

The binding is `main-check`, one required check that main's own copy makes. The loop is how agents plan, build and review here. This page says what holds each of them, and what does not. The limits stand in full in the README of [the binding](https://github.com/clerk-of-works-org/clerk-of-works/blob/main/tools/main_check/README.md) and of [the loop guard](https://github.com/clerk-of-works-org/clerk-of-works/blob/main/tools/loop_guard/README.md). Clerk itself has [a page of its own](threat-model.md). What holds a line is one of four: **a permission**, which is a rule or setting at the code host; **a check in code**; **only an instruction**, which an agent may fail to follow; or **nothing**. An instruction is not a control. A line held by a permission is true only where a person has made that setting. How a line is known is one of three: **(tried)**, it was seen on GitHub in this repository in December 2026, by the page's planner or by an earlier session that recorded it, and the line links to where; **(read)**, it stands in code, settings or documents, or only tests against an imitated GitHub show it; **(not tried)**, neither. Until the tries that [#364](https://github.com/clerk-of-works-org/clerk-of-works/issues/364) lists are done, take the binding's answers on another project as advice.

## Who is trusted

| Who or what                          | What rests on it                                                                            | Known  |
| ------------------------------------ | ------------------------------------------------------------------------------------------- | ------ |
| **The owner's account**              | Whoever can use it can approve a plan and a merge.                                          | (read) |
| **Administrators**                   | They can change or go round the merge rules, and nothing here holds them.                   | (read) |
| **The code host**                    | Its records say who approved what, and when. No copy is kept.                               | (read) |
| **Main's own code and settings**     | They judge a change, and the start of work. So what is merged there judges the next one.    | (read) |
| **Not trusted: a branch**            | It can hold its own workflow, settings and tests, and its other checks can be edited by it. | (read) |
| **Not trusted: what an agent reads** | It is information, and may hold planted orders.                                             | (read) |
| **Not trusted: an agent's word**     | Which model it is, and what it says it ran, are its own claim.                              | (read) |

## What the binding holds

| What                                     | What happens, and where that ends                                                                                                                                                                                                                                                                                          | What holds it   | Known   |
| ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- | ------- |
| **A branch changes the check**           | GitHub takes this workflow from main, and the app lets in only that file on main. It uses main's code and settings.                                                                                                                                                                                                        | a permission    | (read)  |
| **A change to the judge itself**         | It waits for the owner, and the check names each file: Clerk's own code on [#600](https://github.com/clerk-of-works-org/clerk-of-works/issues/600), other files under the tools folder on [#451](https://github.com/clerk-of-works-org/clerk-of-works/issues/451).                                                         | a check in code | (tried) |
| **Another check with the same name**     | The merge rule accepts the check from one app only.                                                                                                                                                                                                                                                                        | a permission    | (read)  |
| **Somebody switches it off**             | Only those who may edit or bypass the merge rules can. The agents' account may not bypass them, and cannot see who may.                                                                                                                                                                                                    | a permission    | (read)  |
| **The check never answers**              | Without an answer the merge waits.                                                                                                                                                                                                                                                                                         | a permission    | (read)  |
| **A job breaks off**                     | That is never a pass. The check may say `refused:` though no test ran, as on [#451](https://github.com/clerk-of-works-org/clerk-of-works/issues/451).                                                                                                                                                                      | a check in code | (tried) |
| **A setting is missing**                 | Without a name, the app or a person, no pass is given. Here, without the list of what defines the checks, of the judge's code or of tests, fewer files wait, and it can pass. Without the list of ordinary files, more wait.                                                                                               | a check in code | (read)  |
| **Which version judged**                 | The first line of the check's summary names main's commit, as on [#600](https://github.com/clerk-of-works-org/clerk-of-works/issues/600).                                                                                                                                                                                  | a check in code | (tried) |
| **A push after the approval**            | In the three cases recorded, [#361](https://github.com/clerk-of-works-org/clerk-of-works/issues/361), [#378](https://github.com/clerk-of-works-org/clerk-of-works/issues/378) and [#402](https://github.com/clerk-of-works-org/clerk-of-works/issues/402), the approval goes. A push that only brings main in can keep it. | a permission    | (tried) |
| **An agent approves, or pushes to main** | A code owner must approve, and the agents' account may not update main. No refusal was looked for.                                                                                                                                                                                                                         | a permission    | (read)  |
| **The change's tests are honest**        | The change's own code runs in them, and each pass says so.                                                                                                                                                                                                                                                                 | nothing         | (read)  |

## What the loop holds

| What                                | What happens, and where that ends                                                                                                                                                                                         | What holds it       | Known   |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ------- |
| **What starts a plan or a build**   | Code asks GitHub whether the owner merged or approved. But a session goes by its instructions: only its text makes a session ask, and obey the answer.                                                                    | only an instruction | (read)  |
| **What an agent reads**             | Issues, comments and files are to be taken as information. A planted text could still steer a session.                                                                                                                    | only an instruction | (read)  |
| **Whose text the tools count**      | They count text from only the accounts in the guard's settings. The code cannot tell who used one.                                                                                                                        | a check in code     | (read)  |
| **What each role's account can do** | All four roles and the interface share one. It writes branches, comments and reviews, and cannot merge into main.                                                                                                         | a permission        | (read)  |
| **One role taken for another**      | The account is the same, so an engineer's session could post a review that counts.                                                                                                                                        | only an instruction | (read)  |
| **Which model did the work**        | The session says it itself.                                                                                                                                                                                               | only an instruction | (read)  |
| **A build keeps to its card**       | The files are compared with the card's list, as on [#600](https://github.com/clerk-of-works-org/clerk-of-works/issues/600), where all was in order. No refusal was looked for, and what is inside a file is not compared. | a check in code     | (tried) |
| **An agent's list of "never"**      | It names acts such as skipping hooks, or stopping another's loop. An agent may still do it.                                                                                                                               | only an instruction | (read)  |
| **The reviewer's `ready`**          | It is advice: no merge rule reads it.                                                                                                                                                                                     | only an instruction | (read)  |

## What the owner could fail to see

| What                                       | What happens, and where that ends                                                                                                      | What holds it   | Known  |
| ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- | --------------- | ------ |
| **A push while the approval page is open** | It is not stopped. Look at the files that the check names before merging.                                                              | nothing         | (read) |
| **An edited review or description**        | The tools read the text as it is now.                                                                                                  | nothing         | (read) |
| **A file that is on no list**              | Here it counts as ordinary, by choice, unless its name is a usual one. Another project's waits, unless that project chooses otherwise. | nothing         | (read) |
| **A build that names the wrong card**      | It passes if that card lists its files. The owner sees the card's number and heading.                                                  | nothing         | (read) |
| **A session that never started**           | A clocked run tells the owner on the issue, and can be late.                                                                           | a check in code | (read) |

## What is not claimed

1. **To hold an administrator.** Whoever runs the repository can change its rules.
2. **To show that the code is right.** The tests that ran are the change's own.
3. **To show that the owner read the change.** The record shows an approval, not what was read.
4. **To keep the roles independent.** They share one account.
5. **To make an agent follow its instructions.** It can be led astray by what it reads.
6. **To keep a secret from a branch.** A branch's workflow can read a repository secret before anything is merged.
7. **To hold on another project before it is tried there.** Its settings and merge rules are its own.
8. **To know every way round.** The tries so far are few, and somebody may find another.

## Gaps and their homes

| Gap                                                               | Home                                                                    |
| ----------------------------------------------------------------- | ----------------------------------------------------------------------- |
| **Tries still to do, and a push while the approval page is open** | [#364](https://github.com/clerk-of-works-org/clerk-of-works/issues/364) |
| **Tests that a build can make pass**                              | [#360](https://github.com/clerk-of-works-org/clerk-of-works/issues/360) |
| **Tries that run on a schedule**                                  | [#371](https://github.com/clerk-of-works-org/clerk-of-works/issues/371) |
| **Secrets that a branch can read**                                | [#579](https://github.com/clerk-of-works-org/clerk-of-works/issues/579) |
| **A session that starts late or not at all**                      | [#594](https://github.com/clerk-of-works-org/clerk-of-works/issues/594) |
| **Code hosts other than GitHub**                                  | [#401](https://github.com/clerk-of-works-org/clerk-of-works/issues/401) |
| **All roles share one account**                                   | [#316](https://github.com/clerk-of-works-org/clerk-of-works/issues/316) |
| **An edited review leaves no trace**                              | no issue yet                                                            |
| **A file on no list passes here**                                 | no issue yet                                                            |
