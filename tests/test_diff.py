"""CLI tests for the read-only diff extension."""
from tests.cli import CLI


def report(*lines):
    """Expected stdout: one labelled line per change plus the summary row."""
    return "".join(line + "\n" for line in lines)


class DiffTests(CLI):
    def taskbook_example(self):
        """Build the task sheet example: OLD={a,gone,keep}, NEW={a',b,keep}."""
        self.save("a.txt", "old", "a")
        self.save("gone.txt", "g", "gone")
        old = self.save("keep.txt", "k", "keep")
        self.put("a.txt", "new")
        self.git("add", "a.txt")
        self.git("commit", "modify a")
        self.put("b.txt", "b")
        self.git("add", "b.txt")
        self.git("commit", "add b")
        self.git("rm", "gone.txt")
        self.git("commit", "remove gone")
        return old, self.repo.head

    def unique_prefix(self, oid):
        """Shortest prefix of oid that matches no other commit."""
        ids = self.repo.ids()
        size = 1
        while any(i != oid and i.startswith(oid[:size]) for i in ids):
            size += 1
        return oid[:size]

    def test_same_commit_is_empty_diff(self):
        old = self.save("keep.txt", "k", "first")
        self.assertEqual(self.git("diff", old, old), "A=0 M=0 D=0\n")

    def test_empty_to_full_and_back(self):
        empty = self.repo.head
        only_a = self.save("a.txt", "one", "first file")
        both = self.save("b.txt", "two", "second file")
        self.assertEqual(self.git("diff", empty, both),
                         report("A a.txt", "A b.txt", "A=2 M=0 D=0"))
        self.assertEqual(self.git("diff", both, empty),
                         report("D a.txt", "D b.txt", "A=0 M=0 D=2"))
        self.assertEqual(self.git("diff", empty, only_a),
                         report("A a.txt", "A=1 M=0 D=0"))

    def test_mixed_changes_sorted_by_name(self):
        old, new = self.taskbook_example()
        self.assertEqual(self.git("diff", old, new),
                         report("M a.txt", "A b.txt", "D gone.txt", "A=1 M=1 D=1"))

    def test_binary_and_names_with_spaces(self):
        self.save("data.bin", b"\x00\x01\xff", "binary v1")
        old = self.save("my file.txt", "space v1", "space v1")
        self.put("data.bin", b"\x00\x02\xfe")
        self.git("add", "data.bin")
        self.git("commit", "binary v2")
        self.put("my file.txt", "space v2")
        self.git("add", "my file.txt")
        self.git("commit", "space v2")
        new = self.repo.head
        self.assertEqual(self.git("diff", old, new),
                         report("M data.bin", "M my file.txt", "A=0 M=2 D=0"))

    def test_working_tree_and_stage_do_not_leak(self):
        self.save("a.txt", "committed", "a")
        old = self.save("keep.txt", "k", "keep")
        self.put("a.txt", "dirty working copy")
        self.git("add", "a.txt")
        self.put("untracked.txt", "noise")
        self.assertEqual(self.git("diff", old, old), "A=0 M=0 D=0\n")
        self.assertEqual(self.git("diff", old, self.repo.head), "A=0 M=0 D=0\n")

    def test_unique_prefixes_of_any_length(self):
        old, new = self.taskbook_example()
        expected = report("M a.txt", "A b.txt", "D gone.txt", "A=1 M=1 D=1")
        for a in (self.unique_prefix(old), old[:8], old[:40]):
            for b in (self.unique_prefix(new), new[:8], new[:40]):
                self.assertEqual(self.git("diff", a, b), expected)

    def test_ambiguous_prefix(self):
        for i in range(32):
            self.save(str(i), str(i), "bulk " + str(i))
        ids = self.repo.ids()
        shared = next(i[:1] for i in ids
                      if any(j[:1] == i[:1] and j != i for j in ids))
        self.assertEqual(self.git("diff", shared, ids[0], code=1),
                         "Ambiguous commit id.\n")

    def test_bad_operands_and_missing_ids(self):
        old = self.save("a.txt", "one", "first")
        for args in [(), ("only-one",), (old, old, old)]:
            self.assertEqual(self.git("diff", *args, code=1), "Incorrect operands.\n")
        for args in [("fffffff", old), (old, "fffffff")]:
            self.assertEqual(self.git("diff", *args, code=1),
                             "No commit with that id exists.\n")

    def test_failures_print_nothing_partial_and_are_read_only(self):
        old, new = self.taskbook_example()
        before = self.image()
        for args in [(), ("fffffff", old), (old, "fffffff"), (old, old, old)]:
            self.git("diff", *args, code=1)
        self.assertEqual(self.image(), before)

    def test_success_is_read_only(self):
        old, new = self.taskbook_example()
        before = self.image()
        self.assertEqual(self.git("diff", old, new),
                         report("M a.txt", "A b.txt", "D gone.txt", "A=1 M=1 D=1"))
        self.assertEqual(self.image(), before)
