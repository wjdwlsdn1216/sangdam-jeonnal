"""받기 스크립트의 오류 처리. 실제 API는 부르지 않고 urlopen과 sleep을 가짜로 바꾼다."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fetch_ftc  # noqa: E402
import fetch_genrank  # noqa: E402

FAKE_KEY = "test+key/for=tests"


def ok(obj):
    return io.BytesIO(obj if isinstance(obj, bytes) else json.dumps(obj).encode())


def http_error(code, body="", headers=None):
    return urllib.error.HTTPError("https://example.invalid/", code, "x", headers or {}, io.BytesIO(body.encode()))


class Base(unittest.TestCase):
    module = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.sleep = self.patch("time.sleep")
        self.urlopen = self.patch("urllib.request.urlopen")
        for name, value in (("KEY", FAKE_KEY), ("OUT", self.out)):
            p = mock.patch.object(self.module, name, value)
            p.start()
            self.addCleanup(p.stop)

    def patch(self, target):
        p = mock.patch(target)
        self.addCleanup(p.stop)
        return p.start()

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = self.module.main(*args)
        self.assertNotIn(FAKE_KEY, out.getvalue())
        return code, out.getvalue()


class GenrankGet(Base):
    module = fetch_genrank

    def get(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return fetch_genrank.get("/runs")

    def test_404_is_none(self):
        self.urlopen.side_effect = [http_error(404)]
        self.assertIsNone(self.get())

    def test_429_waits_then_retries(self):
        self.urlopen.side_effect = [http_error(429, '{"retry_after_seconds": 7}'), ok({"a": 1})]
        self.assertEqual(self.get(), {"a": 1})
        self.assertIn(mock.call(8), self.sleep.call_args_list)

    def test_429_without_json_uses_header(self):
        self.urlopen.side_effect = [http_error(429, "<html>", {"Retry-After": "12"}), ok({})]
        self.get()
        self.assertIn(mock.call(13), self.sleep.call_args_list)

    def test_429_long_wait_is_quota(self):
        self.urlopen.side_effect = [http_error(429, '{"retry_after_seconds": 40000}')]
        with self.assertRaises(fetch_genrank.QuotaExceeded):
            self.get()
        self.assertEqual(self.urlopen.call_count, 1)

    def test_timeout_then_success(self):
        self.urlopen.side_effect = [TimeoutError("timed out"), urllib.error.URLError("down"), ok({"a": 1})]
        self.assertEqual(self.get(), {"a": 1})

    def test_gives_up_after_tries(self):
        self.urlopen.side_effect = TimeoutError("timed out")
        with self.assertRaises(fetch_genrank.FetchError):
            self.get()
        self.assertEqual(self.urlopen.call_count, fetch_genrank.TRIES)

    def test_server_error_and_broken_json_retry(self):
        self.urlopen.side_effect = [http_error(503), ok(b'{"a": '), ok({"a": 1})]
        self.assertEqual(self.get(), {"a": 1})

    def test_401_stops_and_hides_key(self):
        self.urlopen.side_effect = [http_error(401, f"bad key {FAKE_KEY}")]
        with self.assertRaises(fetch_genrank.KeyRejected) as c:
            self.get()
        self.assertNotIn(FAKE_KEY, str(c.exception))

    def test_key_is_not_in_url(self):
        self.urlopen.side_effect = [ok({})]
        self.get()
        self.assertNotIn("key", self.urlopen.call_args[0][0].full_url)


class GenrankMain(Base):
    module = fetch_genrank

    def lists(self):
        run = {"week_start": "2026-01-11", "status": "completed", "scope": "national"}
        question = {"slug": "q1", "status": "active", "first_measured_week": "2026-01-04"}
        return [ok({"runs": [run]}), ok({"questions": [question]}), ok({"rankings": [1]})]

    def test_no_key(self):
        with mock.patch.object(fetch_genrank, "KEY", ""):
            self.assertEqual(self.run_main()[0], 1)
        self.urlopen.assert_not_called()

    def test_saves_each_week_and_skips_saved(self):
        self.urlopen.side_effect = self.lists() + [ok({"responses": [1]}), ok({"responses": [2]})]
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(sorted(p.name for p in (self.out / "results/q1").iterdir()), ["2026-01-04.json", "2026-01-11.json"])
        self.urlopen.side_effect = self.lists()
        self.assertEqual(self.run_main()[0], 0)

    def test_quota_keeps_what_was_received(self):
        self.urlopen.side_effect = self.lists() + [ok({"responses": [1]}), http_error(429, '{"retry_after_seconds": 9999}')]
        code, text = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("남은 1건", text)
        self.assertTrue((self.out / "results/q1/2026-01-04.json").exists())

    def test_broken_saved_file_is_fetched_again(self):
        p = self.out / "results/q1/2026-01-04.json"
        p.parent.mkdir(parents=True)
        p.write_text('{"responses": [', encoding="utf-8")
        self.urlopen.side_effect = self.lists() + [ok({"responses": [1]}), ok({"responses": [2]})]
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"responses": [1]})

    def test_empty_week_is_reported_not_saved(self):
        self.urlopen.side_effect = self.lists() + [http_error(404), ok({"responses": [2]})]
        code, text = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("답이 없는 주 1건", text)
        self.assertFalse((self.out / "results/q1/2026-01-04.json").exists())

    def test_empty_latest_week_is_failure(self):
        """새 주가 일부만 왔을 때 성공으로 끝나면 '답 0편 중 0편'인 화면이 배포된다."""
        self.urlopen.side_effect = self.lists() + [ok({"responses": [1]}), ok({"responses": []})]
        code, text = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("2026-01-11", text)
        self.assertFalse((self.out / "results/q1/2026-01-11.json").exists())

    def two(self):
        """질문 둘, 주 둘(2026-01-04, 01-11)."""
        a, b, c = self.lists()
        q = [{"slug": s, "status": "active", "first_measured_week": "2026-01-04"} for s in ("q1", "q2")]
        return [a, ok({"questions": q}), c]

    @staticmethod
    def ai(n):
        return {"responses": [{"model_id": f"m{i}"} for i in range(n)]}

    def put(self, q, week, n):
        fetch_genrank.save(f"results/{q}/{week}.json", self.ai(n))

    def saved(self, q, week):
        return len(json.loads((self.out / f"results/{q}/{week}.json").read_text(encoding="utf-8"))["responses"])

    def test_partial_answers_are_fetched_again(self):
        """한 질문에 AI 일부의 답만 받아 두었으면 다 받은 것으로 보지 않는다."""
        for q, w, n in (("q1", "2026-01-04", 3), ("q2", "2026-01-04", 3), ("q1", "2026-01-11", 3), ("q2", "2026-01-11", 1)):
            self.put(q, w, n)
        self.urlopen.side_effect = self.two() + [ok(self.ai(3))]
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.urlopen.call_count, 4)
        self.assertEqual(self.saved("q2", "2026-01-11"), 3)

    def test_partial_latest_week_is_failure(self):
        for q in ("q1", "q2"):
            self.put(q, "2026-01-04", 3)
        self.urlopen.side_effect = self.two() + [ok(self.ai(3)), ok(self.ai(2))]
        code, text = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("q2 2종", text)

    def test_whole_week_smaller_than_last_is_checked_once_more_then_accepted(self):
        """그 주 전체가 지난 주보다 적으면 다시 받아 보고, 그래도 같으면 묻는 AI가 준 것으로 보고 멈추지 않는다."""
        for q in ("q1", "q2"):
            self.put(q, "2026-01-04", 3)
            self.put(q, "2026-01-11", 2)
        self.urlopen.side_effect = self.two() + [ok(self.ai(2)), ok(self.ai(2))]
        code, text = self.run_main()
        self.assertEqual((code, self.urlopen.call_count), (0, 5))
        self.assertIn("2종으로 그 전 주의 3종보다", text)

    def test_smaller_answer_does_not_replace_saved_one(self):
        for q, w, n in (("q1", "2026-01-04", 3), ("q2", "2026-01-04", 2), ("q1", "2026-01-11", 3), ("q2", "2026-01-11", 3)):
            self.put(q, w, n)
        self.urlopen.side_effect = self.two() + [ok(self.ai(1))]
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.saved("q2", "2026-01-04"), 2)

    def test_list_failure_keeps_old_lists(self):
        (self.out / "runs.json").write_text("old", encoding="utf-8")
        self.urlopen.side_effect = self.lists()[:1] + [http_error(404), ok({"rankings": [1]})]
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual((self.out / "runs.json").read_text(encoding="utf-8"), "old")

    def test_sunday_is_judged_in_kst(self):
        saturday_utc = datetime(2026, 12, 19, 16, 0, tzinfo=timezone.utc)  # KST로는 일요일 01시
        self.assertEqual(fetch_genrank.pause_seconds(saturday_utc), fetch_genrank.PAUSE_SUNDAY)
        self.assertEqual(fetch_genrank.pause_seconds(saturday_utc + timedelta(days=1)), fetch_genrank.PAUSE)
        self.assertLessEqual(60 / fetch_genrank.PAUSE_SUNDAY, 10)
        self.assertLessEqual(60 / fetch_genrank.PAUSE, 30)


class Ftc(Base):
    module = fetch_ftc

    def test_pages_are_joined(self):
        self.urlopen.side_effect = [ok({"totalCount": 3, "items": [1, 2]}), ok({"totalCount": 3, "items": [3]})]
        self.assertEqual(fetch_ftc.all_items("op", yr="2025"), (3, [1, 2, 3]))

    def test_short_result_does_not_overwrite(self):
        old = self.out / "startup_cost_2025.json"
        old.write_text("[0]", encoding="utf-8")
        self.urlopen.side_effect = [ok({"totalCount": 3, "items": [1]}), ok({"totalCount": 3, "items": []}), ok({"totalCount": 1, "items": [9]})]
        code, _ = self.run_main(["2025"])
        self.assertEqual(code, 2)
        self.assertEqual(old.read_text(encoding="utf-8"), "[0]")
        self.assertEqual((self.out / "stores_2025.json").read_text(encoding="utf-8"), "[9]")

    def test_zero_items_is_failure(self):
        self.urlopen.side_effect = [ok({"totalCount": 0, "items": []})]
        with self.assertRaises(fetch_ftc.FetchError):
            fetch_ftc.all_items("op", yr="2099")

    def test_key_error_sent_as_xml_with_200(self):
        self.urlopen.side_effect = [ok(b"<OpenAPI_ServiceResponse>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</OpenAPI_ServiceResponse>")]
        self.assertEqual(self.run_main(["2025"])[0], 1)
        self.assertEqual(self.urlopen.call_count, 1)

    def test_timeout_retries_then_fails_without_key(self):
        self.urlopen.side_effect = OSError(f"cannot open ?serviceKey={fetch_ftc.urllib.parse.quote_plus(FAKE_KEY)}")
        with self.assertRaises(fetch_ftc.FetchError) as c:
            fetch_ftc.page("op", 1, 10)
        self.assertEqual(self.urlopen.call_count, fetch_ftc.TRIES)
        self.assertNotIn(fetch_ftc.urllib.parse.quote_plus(FAKE_KEY), str(c.exception))

    def test_no_key(self):
        with mock.patch.object(fetch_ftc, "KEY", ""):
            self.assertEqual(self.run_main([])[0], 1)


if __name__ == "__main__":
    unittest.main()
