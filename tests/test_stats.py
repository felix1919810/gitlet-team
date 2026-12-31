"""Exercise stats through the command line in isolated repositories."""
from tests.cli import CLI


class StatsTests(CLI):
    def check_output(self, expected, *args, code=0):
        before = self.image()
        output = self.git("stats", *args, code=code)
        self.assertEqual(self.image(), before)
        self.assertEqual(output, expected)

    def check_counts(self, commits, entries, blobs, logical, unique):
        self.check_output(
            f"commits={commits}\nentries={entries}\nblobs={blobs}\n"
            f"logical_bytes={logical}\nunique_bytes={unique}\n"
        )

    def test_initial_commit(self):
        self.check_counts(1, 0, 0, 0, 0)

    def test_repeated_content_across_names_and_commits(self):
        self.save("a", "abc", "first")
        self.save("b", "abc", "second")
        self.check_counts(3, 3, 1, 9, 3)

    def test_empty_binary_and_utf8(self):
        self.save("empty", b"", "empty")
        self.save("data", b"\xff\x00", "binary")
        self.save("text", "中", "utf8")
        self.check_counts(4, 6, 3, 7, 5)

    def test_aliases_share_one_head(self):
        self.save("a", "abc", "first")
        self.git("branch", "alias")
        self.git("branch", "other")
        self.check_counts(2, 1, 1, 3, 3)

    def test_divergent_heads_share_ancestor(self):
        self.save("a", "x", "base")
        self.git("branch", "side")
        self.save("a", "yy", "left")
        self.git("checkout", "side")
        self.save("a", "zzz", "right")
        self.check_counts(4, 3, 3, 6, 6)

    def test_merge_keeps_second_parent_after_branch_deletion(self):
        self.git("branch", "side")
        self.save("a", "A", "left")
        self.git("checkout", "side")
        self.save("b", "BB", "right")
        self.git("checkout", "master")
        self.git("merge", "side")
        self.git("rm-branch", "side")
        self.check_counts(4, 4, 2, 6, 3)

    def test_reset_excludes_unreachable_history(self):
        first = self.save("a", "x", "keep")
        self.save("a", "gone", "discard")
        self.git("reset", first)
        self.check_counts(2, 1, 1, 1, 1)

    def test_staging_and_working_files_ignored(self):
        self.save("a", "abc", "tracked")
        self.git("rm", "a")
        self.put("b", "staged")
        self.git("add", "b")
        self.put("b", "modified")
        self.put("c", "untracked")
        self.check_counts(2, 1, 1, 3, 3)

    def test_extra_operand(self):
        self.check_output("Incorrect operands.\n", "master", code=1)

    def test_damaged_history_has_no_partial_output(self):
        first = self.save("a", "old", "first")
        self.save("a", "new", "second")
        blob = self.repo.snapshot(first)["a"]
        (self.repo.meta / "blobs" / blob).write_bytes(b"broken")
        self.check_output(f"Damaged object: {blob}\n", code=1)
