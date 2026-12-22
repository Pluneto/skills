import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BENCH = HERE.parent / "scripts" / "bench.py"
HAIKU, SONNET, OPUS, FABLE = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6", "claude-fable-5-2"
ALL = (HAIKU, SONNET, OPUS, FABLE)
SOLVED = {"answer.txt": "good\n", "second.txt": "good\n"}


class BenchCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.top = Path(holder.name)
        self.home, self.repo, self.bin = self.top / "home", self.top / "repo", self.top / "bin"
        for folder in (self.home, self.repo, self.bin):
            folder.mkdir()
        for source, name in (("standin_claude.py", "claude"), ("standin_bwrap.sh", "bwrap")):
            shutil.copy(HERE / source, self.bin / name)
            (self.bin / name).chmod(0o755)
        self.env = {"PATH": f"{self.bin}:{os.environ['PATH']}", "HOME": str(self.home), "LANG": "C.UTF-8",
                    "CLAUDE_CODE_EFFORT_LEVEL": "max", "MY_SECRET": "x",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        self.script(attempt={"default": {"write": SOLVED}})
        self.git("init", "-q")
        (self.repo / "answer.txt").write_text("bad\n")
        (self.repo / "CLAUDE.md").write_text("rules\n<!-- benchmark:start -->\nuse haiku\n<!-- benchmark:end -->\n")
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "settings.json").write_text('{"sandbox": {"enabled": false}, "model": "x"}')
        self.commit("start")
        for name, text in SOLVED.items():
            (self.repo / name).write_text(text)
        (self.repo / "check.sh").write_text("grep -q good answer.txt\n")
        self.commit("fix")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], env=self.env, check=True, capture_output=True, text=True).stdout

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def script(self, **plan):
        (self.bin / "script.json").write_text(json.dumps(plan))

    def calls(self, kind):
        path = self.bin / "calls.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
        return [row for row in rows if row["kind"] == kind]

    def bench(self, *args, code=0):
        run = subprocess.run([sys.executable, str(BENCH), *args], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def task(self, name="one", requirements=None, prove=True, **fields):
        self.bench("draft", name, "HEAD", "--hidden", "check.sh")
        path = self.repo / "benchmark" / "tasks" / name / "task.json"
        data = json.loads(path.read_text())
        data.update(kind="code", prompt="Make the answer good.", regression="test -f answer.txt",
                    requirements=requirements or [{"id": "a", "text": "answer is good", "check": "bash check.sh"},
                                                  {"id": "b", "text": "second is good", "check": "grep -q good second.txt"}])
        data.update(fields)
        path.write_text(json.dumps(data))
        if prove:
            self.bench("validate", name)
        return path

    def results(self):
        path = self.repo / "benchmark" / "results.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


class WallTests(BenchCase):
    def setUp(self):
        super().setUp()
        (self.bin / "socat").write_text("")
        (self.bin / "socat").chmod(0o755)

    def test_a_machine_whose_wall_holds_is_accepted_and_nothing_planted_stays(self):
        self.assertIn("ok: Claude Code 2.1.355", self.bench("check"))
        self.assertEqual([p for p in self.top.rglob("*canary*")], [])

    def test_a_machine_that_leaks_a_file_is_refused(self):
        for place in ("/.claude/", "/benchmark/.raw/", "/work/canary-", "/tmp/bench-canary-"):
            with self.subTest(place):
                self.script(wall={"default": {"leaks": place}})
                self.assertIn("let a run read a planted file", self.bench("check", code=1))

    def test_a_machine_that_reaches_the_internet_is_refused(self):
        self.script(wall={"default": {"leaks": "example.com"}})
        self.assertIn("did not block Bash https://example.com", self.bench("check", code=1))


class FairnessTests(BenchCase):
    def test_a_command_in_the_wrong_project_leaves_nothing_behind(self):
        for command in (("validate",), ("run", "--limit", "5"), ("plan",), ("report",)):
            with self.subTest(command[0]):
                self.assertIn("no active tasks", self.bench(*command, code=1))
                self.assertFalse((self.repo / "benchmark").exists())

    def test_past_requests_are_listed_without_command_and_system_text(self):
        folder = self.home / ".claude" / "projects" / "".join(c if c.isalnum() else "-" for c in str(self.repo.resolve()))
        folder.mkdir(parents=True)
        rows = [{"type": "user", "timestamp": "2", "message": {"content": "add a\nlogin page"}},
                {"type": "user", "timestamp": "1", "message": {"content": "fix the build"}},
                {"type": "user", "timestamp": "3", "message": {"content": "<command-name>/x</command-name>"}},
                {"type": "user", "timestamp": "4", "isMeta": True, "message": {"content": "hidden note"}},
                {"type": "user", "timestamp": "5", "message": {"content": [{"type": "tool_result"}]}},
                {"type": "assistant", "timestamp": "6", "message": {"content": "answer"}}]
        (folder / "a.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\nbroken")
        self.assertEqual(self.bench("requests"), "- fix the build\n- add a login page\n")

    def test_a_fair_task_is_proven(self):
        self.task(prove=False)
        self.assertIn("1 of 1 tasks proven", self.bench("validate"))

    def test_a_check_that_already_passes_on_untouched_code_is_rejected(self):
        self.task(prove=False, requirements=[{"id": "a", "text": "file exists", "check": "test -f answer.txt"}])
        self.assertIn("untouched code: a is met, but must be not met", self.bench("validate", code=1))

    def test_a_solution_that_misses_a_requirement_is_rejected(self):
        self.task(prove=False, requirements=[{"id": "a", "text": "impossible", "check": "false"}])
        self.assertIn("real solution: a is not met, but must be met", self.bench("validate", code=1))

    def test_a_judge_that_cannot_settle_a_requirement_rejects_the_task(self):
        self.script(judge={"default": {"verdict": "unknown"}})
        self.task(prove=False, requirements=[{"id": "a", "text": "clear"}])
        self.assertIn("the judge cannot settle a", self.bench("validate", code=1))

    def test_an_unproven_or_edited_task_does_not_run(self):
        path = self.task()
        path.write_text(path.read_text().replace("Make the answer good.", "Changed."))
        self.assertIn("not proven fair yet: one", self.bench("run", "haiku", "--limit", "5", code=1))


class AttemptTests(BenchCase):
    def test_an_attempt_is_scored_by_the_share_of_requirements_met(self):
        self.task()
        self.script(attempt={"default": {"write": {"answer.txt": "good\n"}, "seconds": 42, "usd": 0.5}})
        self.bench("run", "haiku", "high", "--limit", "5")
        row, = self.results()
        self.assertEqual((row["score"], row["model"], row["effort"], row["seconds"], row["usd"]), (50, HAIKU, "high", 42, 0.5))
        self.assertEqual(row["requirements"], {"a": True, "b": False})
        self.assertEqual(row["tokens"], {"in": 10, "cache_read": 30, "cache_write": 40, "out": 20})

    def test_the_time_covers_an_answer_given_in_several_steps(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED, "seconds": 5, "span": 1500}})
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual([r["seconds"] for r in self.results()], [1500])

    def test_an_hour_of_computer_sleep_is_not_counted(self):
        spec = importlib.util.spec_from_file_location("bench", BENCH)
        bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bench)
        stream = self.top / "stream.jsonl"

        def answered(*_):
            stream.write_text("".join(json.dumps({"type": "assistant", "timestamp": f"2026-01-01T{at}Z"}) + "\n"
                                      for at in ("10:00:00", "11:05:00")))
            return 0, "", False

        project = types.SimpleNamespace(pay=lambda usd: None, readable=lambda: [])
        for wall, seconds in ((3900, 300), (300, 3900)):
            with mock.patch.multiple(bench, execute=answered, time=mock.Mock(time=mock.Mock(side_effect=[0, wall]),
                                                                            monotonic=mock.Mock(side_effect=[0, 300]))):
                self.assertEqual(bench.ask(project, self.top, stream, "", "haiku", "low", 5, 1, []).seconds, seconds)

    def test_a_rewritten_start_commit_and_a_planted_link_change_nothing(self):
        self.task()
        outside = self.top / "outside.txt"
        outside.write_text("mine")
        self.script(attempt={"default": {"write": SOLVED, "run": f"ln -s {outside} check.sh; git add -A; "
                                         "git -c user.name=x -c user.email=x@x commit -q --amend -m new"}})
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual(([r["score"] for r in self.results()], outside.read_text()), ([100], "mine"))

    def test_breaking_existing_behaviour_scores_zero(self):
        self.task(regression="grep -q rules CLAUDE.md")
        self.script(attempt={"default": {"write": {**SOLVED, "CLAUDE.md": "gone\n"}}})
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual((self.results()[0]["score"], self.results()[0]["regression"]), (0, False))

    def test_an_empty_attempt_scores_zero_without_asking_the_judge(self):
        self.task(requirements=[{"id": "a", "text": "good work"}])
        judged = len(self.calls("judge"))
        self.script(judge={"default": {"verdict": "met"}})
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual(self.results()[0]["score"], 0)
        self.assertEqual(len(self.calls("judge")), judged)

    def test_the_copy_holds_no_answers_and_no_way_around_the_sandbox(self):
        self.task()
        self.bench("run", "haiku", "--limit", "5")
        call, = self.calls("attempt")
        self.assertEqual(call["files"], [".claude", ".git", "CLAUDE.md", "answer.txt"])
        self.assertFalse({"CLAUDE_CODE_EFFORT_LEVEL", "MY_SECRET"} & set(call["env"]))
        settings = json.loads(call["argv"][call["argv"].index("--settings") + 1])
        self.assertTrue(settings["sandbox"]["failIfUnavailable"])
        self.assertFalse(settings["sandbox"]["allowUnsandboxedCommands"])
        self.assertEqual(settings["sandbox"]["filesystem"]["denyRead"], ["/tmp"])
        self.assertIn("CLAUDE_CODE_TMPDIR", call["env"])
        temps = [json.loads(c["argv"][c["argv"].index("--settings") + 1])["sandbox"]["filesystem"]["allowRead"][0]
                 for c in self.calls("probe") + self.calls("attempt")]
        self.assertEqual((len(set(temps)), [t for t in temps if Path(t).exists()]), (len(temps), []))
        base, = (self.home / ".cache/pluneto-benchmark").glob("repo-*/base/*")
        self.assertEqual((base / "CLAUDE.md").read_text(), "rules\n")
        self.assertEqual(json.loads((base / ".claude/settings.json").read_text()), {"model": "x"})

    def test_an_unknown_verdict_counts_as_not_met_and_is_reported(self):
        self.task(requirements=[{"id": "a", "text": "good"}, {"id": "b", "text": "second", "check": "grep -q good second.txt"}])
        self.script(attempt={"default": {"write": SOLVED}}, judge={"default": {"verdict": "unknown"}})
        out = self.bench("run", "haiku", "--limit", "5")
        self.assertEqual((self.results()[0]["score"], self.results()[0]["unknown"]), (50, ["a"]))
        self.assertIn("could not settle, counted as not met: one claude-haiku-5-5 medium: a", out)

    def test_an_attempt_answered_by_another_model_is_not_scored(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED, "speaks_as": SONNET}})
        self.assertIn("another model answered", self.bench("run", "haiku", "--limit", "5"))
        self.assertEqual(self.results(), [])

    def test_a_crash_is_tried_twice_and_never_scored(self):
        self.task()
        self.script(attempt={"default": {"crash": True}})
        self.assertIn("[broken]", self.bench("run", "haiku", "--limit", "5"))
        self.assertEqual((len(self.calls("attempt")), self.results()), (2, []))

    def test_an_effort_level_that_is_not_in_force_is_left_out(self):
        self.task()
        self.script(probe={f"{HAIKU} max": {"effort": "high"}})
        self.assertIn("left out: claude-haiku-5-5 max (got high)", self.bench("run", "haiku", "max", "--limit", "5"))
        self.assertEqual(self.calls("attempt"), [])

    def test_a_misspelled_effort_level_is_refused(self):
        self.task()
        self.assertIn("unknown effort level 'hihg'", self.bench("run", "haiku", "hihg", "--limit", "5", code=1))


class PausingTests(BenchCase):
    def test_a_usage_limit_pauses_and_the_next_run_continues(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED}, OPUS: {"limited": True}})
        self.assertIn("paused: usage limit reached", self.bench("run", "--stage", "1", "--limit", "50", code=3))
        self.assertNotIn(OPUS, {r["model"] for r in self.results()})
        self.assertGreater(json.loads(self.bench("plan", "--json"))["unfinished_left_usd"], 49)
        self.script(attempt={"default": {"write": SOLVED}})
        self.bench("run", "--continue")
        self.assertEqual(json.loads(self.bench("plan", "--json"))["unfinished_left_usd"], 0)
        self.assertEqual(sorted(r["model"] for r in self.results()), sorted([SONNET, OPUS]))

    def test_a_continued_run_keeps_the_approved_limit_and_what_was_spent(self):
        self.task()
        self.task(name="two")
        self.assertIn("no earlier run", self.bench("run", "--continue", code=1))
        self.script(attempt={"default": {"write": SOLVED, "usd": 2}})
        self.bench("run", "--stage", "1", "--limit", "2.5", code=3)
        done = len(self.results())
        self.assertEqual(json.loads(self.bench("plan", "--json"))["unfinished_left_usd"], 0)
        self.bench("run", "--continue", code=3)
        self.assertEqual(len(self.results()), done)

    def test_a_judge_that_crashes_leaves_the_attempt_for_the_next_run(self):
        self.task(requirements=[{"id": "a", "text": "good"}])
        self.script(judge={"default": {"crash": True}}, attempt={"default": {"write": SOLVED}})
        self.assertIn("the next run grades it", self.bench("run", "haiku", "--limit", "5"))
        self.assertEqual(self.results(), [])
        self.script(attempt={"default": {"write": SOLVED}})
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual((len(self.calls("attempt")), [r["score"] for r in self.results()]), (1, [100]))

    def test_the_spending_limit_stops_new_attempts(self):
        self.task()
        self.task(name="two")
        self.script(attempt={"default": {"write": SOLVED, "usd": 2}})
        self.assertIn("spending limit of $2.50 reached", self.bench("run", "--stage", "1", "--limit", "2.5", code=3))
        self.assertLess(len(self.results()), 4)

    def test_paid_credits_stop_the_run_unless_allowed(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED, "credits": True}})
        self.assertIn("paid usage credits", self.bench("run", "haiku", "--limit", "5", code=3))
        self.assertEqual(json.loads(self.bench("plan", "--json"))["unfinished_left_usd"], 0)
        self.bench("run", "haiku", "--limit", "5", "--allow-credits")
        self.assertEqual(len(self.results()), 1)

    def test_a_stop_during_grading_repeats_only_the_grading(self):
        self.task(name="slow", requirements=[{"id": "a", "text": "good", "check": "sleep 3; grep -q good answer.txt"}], regression="")
        child = subprocess.Popen([sys.executable, str(BENCH), "run", "haiku", "--limit", "5"], cwd=self.repo, env=self.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        deadline = time.time() + 30
        while not list((self.repo / "benchmark/.raw").glob("slow.*/attempt.json")) and time.time() < deadline:
            time.sleep(0.05)
        child.send_signal(signal.SIGTERM)
        child.communicate(timeout=20)
        self.assertEqual((child.returncode, self.results()), (130, []))
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual((len(self.calls("attempt")), [r["score"] for r in self.results()]), (1, [100]))

    def test_a_half_written_result_line_is_skipped(self):
        self.task()
        self.bench("run", "haiku", "--limit", "5")
        path = self.repo / "benchmark" / "results.jsonl"
        path.write_text(path.read_text() + '{"attempt": "cut o')
        self.bench("run", "sonnet", "--limit", "5")
        good = [line for line in path.read_text().splitlines() if line.endswith("}")]
        self.assertEqual({json.loads(line)["model"] for line in good}, {HAIKU, SONNET})

    def test_a_new_judge_grades_saved_attempts_again(self):
        self.task(requirements=[{"id": "a", "text": "good"}])
        self.bench("run", "haiku", "--limit", "5")
        config = self.repo / "benchmark" / "config.json"
        data = json.loads(config.read_text())
        data["judge"]["model"] = "claude-opus-9"
        config.write_text(json.dumps(data))
        self.bench("run", "haiku", "--limit", "5")
        self.assertEqual((len(self.calls("attempt")), self.results()[-1]["judge"]), (1, "claude-opus-9"))


class StageTests(BenchCase):
    def play(self, scores, tasks=1):
        self.script(attempt={"default": {"write": SOLVED}, **scores})
        self.bench("run", "--limit", "500")
        count = {}
        for row in self.results():
            key = (row["model"], row["effort"])
            count[key] = count.get(key, 0) + 1
        return count

    def test_a_fast_setup_that_is_good_enough_ends_the_search(self):
        self.task()
        self.assertEqual(self.play({}), {(SONNET, "low"): 3, (OPUS, "low"): 3})
        self.assertIn(f"already good enough: {FABLE}, {HAIKU}", (self.repo / "benchmark/REPORT.md").read_text())

    def test_it_steps_up_from_fast_to_slow_until_the_work_is_good_enough(self):
        self.task()
        count = self.play({"default": {}, HAIKU: {"write": SOLVED}})
        self.assertEqual(count, {(SONNET, "low"): 1, (OPUS, "low"): 1, (SONNET, "medium"): 1, (OPUS, "medium"): 1, (HAIKU, "low"): 3})

    def test_with_cost_preferred_the_cheapest_start_and_the_choice_is_kept(self):
        self.task()
        self.assertEqual(json.loads(self.bench("plan", "--json", "--prefer", "cost"))["setups"], {f"{HAIKU} low": 1, f"{SONNET} low": 1})
        self.assertEqual(json.loads(self.bench("plan", "--json"))["setups"], {f"{SONNET} low": 1, f"{OPUS} low": 1})
        self.script(attempt={"default": {}, f"{HAIKU} medium": {"write": SOLVED}})
        self.bench("run", "--limit", "500", "--prefer", "cost")
        self.assertEqual({(r["model"], r["effort"]) for r in self.results()}, {(HAIKU, "low"), (SONNET, "low"), (HAIKU, "medium")})
        report = self.bench("report")
        self.assertIn("because a cheaper setup is already good enough", report)
        self.assertIn("then the cheaper one wins, then the faster one", report)

    def test_every_step_is_tried_when_nothing_is_good_enough(self):
        self.task()
        count = self.play({"default": {"write": {"answer.txt": "good"}}})
        self.assertEqual(set(count), {(m, e) for m in ALL for e in ("low", "medium", "high")})
        self.assertEqual(sorted(count.values()), [1] * 10 + [3, 3])

    def test_a_lucky_first_run_is_found_out_and_the_search_goes_on(self):
        self.task()
        self.play({"default": {}, SONNET: {"write": SOLVED}})
        path = self.repo / "benchmark/results.jsonl"
        rows = self.results()
        for row in [r for r in rows if r["model"] == SONNET][1:]:
            row["score"] = 0
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.assertEqual(json.loads(self.bench("plan", "--json"))["setups"], {f"{SONNET} medium": 1})

    def test_the_plan_names_the_likely_and_the_highest_cost(self):
        self.task()
        plan = json.loads(self.bench("plan", "--json"))
        self.assertEqual(plan["setups"], {f"{SONNET} low": 1, f"{OPUS} low": 1})
        self.assertLess(plan["usd"], plan["likely_usd"])
        self.assertLess(plan["likely_usd"], plan["most_usd"])

    def test_a_new_model_runs_with_a_fresh_run_of_the_winner(self):
        for number in range(6):
            self.task(name=f"t{number}")
        self.script(attempt={"default": {"write": SOLVED}, SONNET: {"seconds": 10}})
        self.bench("run", "--stage", "1", "--limit", "500")
        self.script(attempt={"default": {"write": SOLVED}}, newest={"opus": "claude-opus-6"})
        plan = json.loads(self.bench("plan", "--json"))
        self.assertEqual(plan["setups"], {"claude-opus-6 low": 6, f"{SONNET} low": 6})

    def test_a_new_model_that_keeps_crashing_does_not_repeat_the_winner_for_ever(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED}, SONNET: {"seconds": 10}})
        self.bench("run", "--stage", "1", "--limit", "500")
        before = len(self.results())
        self.script(attempt={"default": {"write": SOLVED}, "claude-opus-6": {"crash": True}}, newest={"opus": "claude-opus-6"})
        self.bench("run", "--stage", "1", "--limit", "500")
        self.assertEqual(len(self.results()), before + 1)

    def test_a_pause_after_the_new_model_still_repeats_the_winner(self):
        self.task()
        self.script(attempt={"default": {"write": SOLVED}, SONNET: {"seconds": 10}})
        self.bench("run", "--stage", "1", "--limit", "500")
        self.script(attempt={"default": {"write": SOLVED}, SONNET: {"limited": True}}, newest={"opus": "claude-opus-6"})
        self.bench("run", "--stage", "1", "--limit", "500", code=3)
        self.script(attempt={"default": {"write": SOLVED}}, newest={"opus": "claude-opus-6"})
        self.bench("run", "--stage", "1", "--limit", "500")
        self.assertEqual(sorted(r["model"] for r in self.results()), sorted([SONNET, OPUS, SONNET, "claude-opus-6"]))

    def test_a_model_that_crashes_does_not_hold_up_the_later_stages(self):
        self.task()
        self.assertEqual(self.play({OPUS: {"crash": True}}), {(SONNET, "low"): 3})
        self.assertEqual(json.loads(self.bench("report", "--json"))["untested"], [FABLE, HAIKU])

    def test_one_available_model_still_gets_all_stages(self):
        self.task()
        self.script(attempt={"default": {}}, unavailable=["sonnet", "opus", "fable"])
        out = self.bench("run", "--limit", "50")
        self.assertIn("left out: opus", out)
        self.assertEqual(sorted({(r["model"], r["effort"]) for r in self.results()}), [(HAIKU, e) for e in ("high", "low", "medium")])

    def test_no_available_model_means_no_ranking(self):
        self.task()
        self.script(unavailable=["haiku", "sonnet", "opus", "fable"])
        self.assertIn("no ranking is possible", self.bench("run", "--limit", "50", code=1))


class RankingTests(BenchCase):
    def ranking(self, setups, tasks=1, tail=()):
        paths = [self.task(name=f"t{n}", kind="code" if n < 3 else "docs") for n in range(tasks)]
        proof = json.loads((self.repo / "benchmark/proof.json").read_text())
        rows = []
        for (model, effort), (scores, seconds, usd) in setups.items():
            for position in range(tasks):
                row_scores = scores if isinstance(scores, list) else [scores] * tasks
                rows.append(self.row(proof, f"t{position}", model, effort, row_scores[position], seconds, usd))
        rows += [self.row(proof, *item) for item in tail]
        self.assertEqual(len(paths), tasks)
        (self.repo / "benchmark/results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        return json.loads(self.bench("report", "--json"))

    def row(self, proof, task, model, effort, score, seconds, usd, batch="2026-01-01"):
        self.serial = getattr(self, "serial", 0) + 1
        return {"v": 1, "attempt": f"a{self.serial:04}", "batch": batch, "task": task, "task_hash": proof[task], "model": model,
                "effort": effort, "outcome": "finished", "seconds": seconds, "usd": usd, "at": batch, "score": score,
                "tokens": {"in": 1, "cache_read": 0, "cache_write": 0, "out": 1}, "regression": True, "requirements": {},
                "unknown": [], "judge": None, "judge_usd": 0}

    def order(self, report):
        return [row["model"] for row in report["ranking"]]

    def test_nine_points_behind_but_faster_wins(self):
        report = self.ranking({(OPUS, "medium"): (91, 200, 1), (HAIKU, "medium"): (82, 100, 1)})
        self.assertEqual(self.order(report), [HAIKU, OPUS])
        self.assertEqual(report["best_quality"]["model"], OPUS)

    def test_exactly_ten_points_behind_still_counts_as_equal(self):
        self.assertEqual(self.order(self.ranking({(OPUS, "medium"): (90, 200, 1), (HAIKU, "medium"): (80, 100, 1)})), [HAIKU, OPUS])

    def test_eleven_points_behind_loses_however_fast(self):
        self.assertEqual(self.order(self.ranking({(OPUS, "medium"): (91, 200, 1), (HAIKU, "medium"): (80, 10, 0.01)})), [OPUS, HAIKU])

    def test_within_ten_percent_on_time_the_cheaper_one_wins(self):
        self.assertEqual(self.order(self.ranking({(OPUS, "medium"): (90, 100, 2), (SONNET, "medium"): (90, 109, 1)})), [SONNET, OPUS])

    def test_more_than_ten_percent_slower_loses_however_cheap(self):
        self.assertEqual(self.order(self.ranking({(OPUS, "medium"): (90, 100, 2), (SONNET, "medium"): (90, 112, 1)})), [OPUS, SONNET])

    def test_the_same_results_name_the_faster_or_the_cheaper_one(self):
        self.assertEqual(self.order(self.ranking({(OPUS, "medium"): (92, 100, 2), (SONNET, "medium"): (90, 200, 1)})), [OPUS, SONNET])
        self.assertEqual(self.order(json.loads(self.bench("report", "--json", "--prefer", "cost"))), [SONNET, OPUS])
        self.assertEqual(self.order(json.loads(self.bench("report", "--json"))), [SONNET, OPUS])
        self.assertEqual(self.order(json.loads(self.bench("report", "--json", "--prefer", "speed"))), [OPUS, SONNET])

    def test_with_cost_preferred_quality_still_comes_first_and_near_ties_go_to_the_faster(self):
        self.ranking({(OPUS, "medium"): (92, 100, 1.05), (SONNET, "medium"): (90, 200, 1), (HAIKU, "medium"): (60, 10, 0.1)})
        self.assertEqual(self.order(json.loads(self.bench("report", "--json", "--prefer", "cost"))), [OPUS, SONNET, HAIKU])

    def test_a_gap_that_could_be_luck_is_not_certain(self):
        report = self.ranking({(OPUS, "medium"): ([100, 100, 100, 100], 200, 1), (HAIKU, "medium"): ([100, 100, 100, 40], 100, 1)}, tasks=4)
        self.assertEqual((self.order(report), report["ranking"][0]["certain"]), ([OPUS, HAIKU], False))

    def test_a_steady_gap_is_certain(self):
        report = self.ranking({(OPUS, "medium"): ([100, 90, 100, 90], 200, 1), (HAIKU, "medium"): ([50, 40, 50, 40], 100, 1)}, tasks=4)
        self.assertEqual((self.order(report), report["ranking"][0]["certain"]), ([OPUS, HAIKU], True))

    def test_a_clear_winner_for_one_kind_of_work_is_named(self):
        report = self.ranking({(OPUS, "medium"): ([100] * 6, 200, 1), (HAIKU, "medium"): ([100, 100, 100, 95, 95, 95], 100, 1),
                               (SONNET, "medium"): ([20, 20, 20, 100, 100, 100], 10, 1)}, tasks=6)
        self.assertEqual(self.order(report)[0], HAIKU)
        self.assertEqual(report["kinds"]["code"]["setup"], None)
        self.assertEqual(report["kinds"]["docs"]["setup"], {"model": SONNET, "effort": "medium"})

    def test_a_setup_missing_a_task_is_incomplete_and_shrinks_nothing(self):
        report = self.ranking({(OPUS, "medium"): (90, 200, 1), (HAIKU, "medium"): (90, 100, 1)}, tasks=2,
                              tail=[("t0", SONNET, "medium", 100, 1, 1)])
        self.assertEqual(self.order(report), [HAIKU, OPUS])
        self.assertEqual(report["incomplete"], [{"model": SONNET, "effort": "medium", "tasks": 1, "of": 2}])

    def test_no_winner_is_named_when_every_setup_scores_zero(self):
        self.task()
        self.script(attempt={"default": {"write": {"other.txt": "x"}}})
        self.assertIn("Every setup scored 0", self.bench("run", "--limit", "50", "--stage", "1"))
        self.assertIn("no ranking", self.bench("report", "--claude-md", code=1))

    def test_a_slow_day_is_taken_out_of_the_times(self):
        later = [(f"t{n}", model, "medium", 90, seconds, 1, "2026-02-01") for n in range(3) for model, seconds in ((HAIKU, 200), (SONNET, 150))]
        report = self.ranking({(HAIKU, "medium"): (90, 100, 1), (OPUS, "medium"): (90, 300, 1)}, tasks=3, tail=later)
        self.assertEqual(self.order(report), [SONNET, HAIKU, OPUS])
        self.assertAlmostEqual(report["ranking"][0]["seconds"], 75)

    def test_the_model_block_is_replaced_and_the_rest_of_claude_md_stays(self):
        self.ranking({(OPUS, "medium"): (90, 200, 1), (HAIKU, "medium"): (90, 100, 1)})
        for _ in (1, 2):
            self.bench("report", "--claude-md")
        text = (self.repo / "CLAUDE.md").read_text()
        self.assertTrue(text.startswith("rules\n<!-- benchmark:start -->\n## Model choice"))
        self.assertEqual((text.count("benchmark:start"), "use haiku" in text, f"{HAIKU} at medium" in text), (1, False, True))


if __name__ == "__main__":
    unittest.main()
