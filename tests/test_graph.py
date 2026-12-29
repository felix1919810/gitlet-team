"""CLI tests for the read-only graph extension."""
from tests.cli import CLI


class GraphTests(CLI):
    def test_initial_single_node(self):
        initial = self.repo.head
        before = self.image()
        self.assertEqual(self.git("graph"),
                         f"0 {initial[:7]} - *master initial commit\n")
        self.assertEqual(self.image(), before)

    def test_linear_history(self):
        root = self.repo.head
        first = self.save("a", "one", "first change")
        second = self.save("b", "two", "second change")
        expected = (
            f"0 {second[:7]} {first[:7]} *master second change\n"
            f"1 {first[:7]} {root[:7]} - first change\n"
            f"2 {root[:7]} - - initial commit\n"
        )
        self.assertEqual(self.git("graph"), expected)

    def test_hand_example_diamond_merge(self):
        root = self.repo.head
        self.git("branch", "side")
        left = self.save("a", "A", "left")
        self.git("checkout", "side")
        right = self.save("b", "B", "right")
        self.git("checkout", "master")
        self.assertEqual(self.git("merge", "side"), "")
        merged = self.repo.head
        self.assertEqual(self.repo.commit(merged)["parents"], [left, right])
        expected = (
            f"0 {merged[:7]} {left[:7]},{right[:7]} *master Merged side into master.\n"
            f"1 {left[:7]} {root[:7]} - left\n"
            f"1 {right[:7]} {root[:7]} side right\n"
            f"2 {root[:7]} - - initial commit\n"
        )
        before = self.image()
        self.assertEqual(self.git("graph"), expected)
        self.assertEqual(self.image(), before)

    def test_same_head_branch_labels_sorted(self):
        root = self.repo.head
        tip = self.save("a", "A", "shared")
        for name in ("zeta", "beta", "alpha"):
            self.git("branch", name)
        expected = (
            f"0 {tip[:7]} {root[:7]} alpha,beta,*master,zeta shared\n"
            f"1 {root[:7]} - - initial commit\n"
        )
        self.assertEqual(self.git("graph"), expected)

    def test_fork_excludes_other_branch_only_commits(self):
        root = self.repo.head
        self.git("branch", "side")
        first = self.save("a", "A", "master first")
        tip = self.save("b", "B", "master tip")
        self.git("checkout", "side")
        side_only = self.save("c", "C", "side only")
        self.git("checkout", "master")
        expected = (
            f"0 {tip[:7]} {first[:7]} *master master tip\n"
            f"1 {first[:7]} {root[:7]} - master first\n"
            f"2 {root[:7]} - - initial commit\n"
        )
        output = self.git("graph")
        self.assertEqual(output, expected)
        self.assertNotIn(side_only[:7], output)
        self.assertNotIn("side only", output)

    def test_multiline_message_escaping(self):
        root = self.repo.head
        tip = self.save("a", "A", "line one\nline two\rline three\r\nline four")
        expected = (
            f"0 {tip[:7]} {root[:7]} *master "
            "line one\\nline two\\rline three\\r\\nline four\n"
            f"1 {root[:7]} - - initial commit\n"
        )
        self.assertEqual(self.git("graph"), expected)

    def test_extra_operands_rejected_and_read_only(self):
        self.save("a", "A", "first")
        before = self.image()
        for args in [("extra",), ("a", "b"), ("",), ("--", "extra")]:
            self.assertEqual(self.git("graph", *args, code=1),
                             "Incorrect operands.\n")
            self.assertEqual(self.image(), before)

    def test_success_is_read_only_with_dirty_workspace(self):
        root = self.repo.head
        tip = self.save("a", "committed", "base")
        self.put("a", "dirty working copy")
        self.put("untracked.txt", "noise")
        self.put("staged.txt", "staged content")
        self.git("add", "staged.txt")
        before = self.image()
        expected = (
            f"0 {tip[:7]} {root[:7]} *master base\n"
            f"1 {root[:7]} - - initial commit\n"
        )
        self.assertEqual(self.git("graph"), expected)
        self.assertEqual(self.image(), before)
