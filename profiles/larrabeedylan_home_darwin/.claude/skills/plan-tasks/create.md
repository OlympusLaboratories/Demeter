# Create the Tickets, Verify and Report

## Step 8: Create the Tickets

Only after explicit approval, and only what the plan showed. In this order:

1. **Projects.** Reopen or create the ones the user agreed to, and set no initiative on a new one. To reopen, pick the project status whose type is `started`, never by its name.
2. **The scope labels**, where the plan creates or moves something. Create a missing group first, for the whole workspace and not for one team, with one label allowed on a ticket. Then create the label in that group, or move the existing label by making the group its parent. A move keeps the label on the tickets that carry it, so never merge or delete a label instead. Read the label back, and go on only when it shows `<group> › <name>`.
3. **The `needs human` label**, where the plan creates it: for the whole workspace, in no group, with the description from Step 2e.
4. **The initiative's view**, once its label exists, with the values from Step 2f. Then add the view's URL to the initiative's links, and leave its other links as they are. Do only the part the plan showed as missing.
5. **The tickets**, blockers before what they block, and a parent before its subtasks. Set team, project, title, description, assignee, labels and priority on each, and attach the spec's URL as a link titled "Spec". Set the parent on a subtask, and set its project and its full list of labels too, because it takes no label from its parent. Set the blocked-by relations at creation where the tool allows it, else in a second pass, which also adds the relations missing from tickets that already existed. Add the scope label to each existing ticket the plan named. In each description, put the ID in place of the title of every ticket that already exists.

**Read the first ticket back before you create the second, and the first subtask before its sibling.** Compare the **Spec** line, the attached link, the project, the labels and the parent with the plan. When Linear changed or dropped one, stop, report it, and ask how to go on.

Tool notes that will otherwise cost a retry:

- **Pass labels by ID.** A grouped label can come back as `Risk › high risk`, and a name alone can be ambiguous.
- **A label field can replace the entire label set** when you update a ticket, or only add to it. Read the tool's schema and use the form that adds. Where there is none, pass the full intended list, with the labels the ticket already has.
- **Descriptions take literal newlines**, not `\n` escape sequences.

**If a create fails partway through,** stop and report exactly which tickets exist and which don't. Do not retry the whole batch blindly. A create that timed out may still have landed, so look for it first.

---

## Step 9: Verify and Report

Fetch every ticket this run created or changed again, and on a run with a scope label every other ticket in the table too. Confirm, before reporting success:

- each one exists in the project of its own repository,
- each subtask has the right parent, and no other ticket has one,
- assignee, priority and labels are the ones in the approved table,
- the **Repo** and **Spec** lines are in every description, and the spec link is attached,
- the blocking relations match the approved table,
- each ticket the plan gave human steps has them in its `## Human steps` section and shows `needs human`, and no other ticket this run created shows it,
- every ticket in the table shows each scope label, each subtask included, except a ticket the user chose to leave as it is,
- on an initiative run, the view lists every ticket that shows the initiative's label and is not canceled, and the initiative links to the view exactly once.

**Repair a missing scope label:** add it, and read that ticket again. For a ticket that shows a different label of its group, ask as Step 2g does.

Then print a final table in merge order: identifier · title · repository · URL · blocked-by. On an initiative run, print the view's URL below it. Follow it with:

> Next: `/fix-linear <ID>`, started in `<owner/name>` or in a folder that holds its checkout.

Name the first ticket that nothing blocks, and never a parent. **On a run with a phase label, print `Next: /next-task <initiative or project>` instead**, because an earlier phase can still be open. Where the plan has a parent, add that the `/fix-linear` run that merges its last subtask closes it. After a last subtask merged by hand, the user closes it, unless the team closes parents automatically.
