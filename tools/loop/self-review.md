# Self-review, for a project that has no such skill

Do this on the last commit, before each hand-over. Whoever does it tries to show that the change is wrong.

1. **Read the brief again,** line by line, against the whole diff. Name each line that the diff does not do, and each part of the diff that no line asks for.
2. **Run the real scenario,** as a user would and not through a test. Keep what it printed.
3. **Write down the five likeliest ways to fail** in real use, such as an empty input, a second run, another platform or a call that is interrupted. Try each one, and keep what happened.
4. **Take the fix out,** and see each new test fail for the reason it was written. Put the fix back. A test that still passes proves nothing: write it again.
5. **Trace every number** in the pull request to output that is pasted there and was made on the last commit. Delete any that has no such source.
6. **Say what was not tried,** and why.

Fix what you find, commit, and start again at 1. In the pull request, list what you found, what you fixed and what you left.
