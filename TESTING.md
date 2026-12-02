# Verification and acceptance checklist

## Automated offline suite
Run from the project folder:
```sh
python -m pytest -q
```

**15 tests passed during preparation.** They use a throwaway SQLite file and simulated AI/provider HTTP responses; they do not call paid AI services. The suite also verified the same flow end-to-end over real HTTP against a live server on this database, including the 9 normalised tables, the score rows and cascade deletes.

Covered:
- Unauthenticated request rejection; registration/login/logout; cookie attributes.
- Salted password-hash storage and duplicate registration validation.
- PDF text extraction, invalid extension/content, oversized upload, empty/scanned PDF rejection.
- Five-answer flow, blank/duplicate answers, completion and score arithmetic.
- Cross-account read/write/evaluate/delete isolation.
- Account deletion cascading to interviews and auth sessions.
- Browser cross-origin mutation rejection.
- AI timeout preserving saved answers.
- Invalid AI JSON/schema rejecting a new interview.
- Out-of-range rubric values rejected.
- OpenRouter and Gemini adapter request/response shapes (mocked HTTP).
- Missing provider configuration error.
- Normalized storage: exactly 5 question rows per interview, 1 answer + 1 evaluation + 4 rubric-criterion rows per answer, DECIMAL scores read back from the database, and SQL `AVG()` over the criterion rows matching the Python-computed averages.
- Cascade deletes: deleting an interview removes its questions, answers, evaluations and report rows; deleting an account removes sessions and interviews.
- Uploaded-PDF resume rows are linked to the interview and cannot be reused by another account.

## Browser checks
Chromium automation was used to verify real registration, dashboard rendering, PDF extraction, disabled AI start without credentials and mobile settings layout without horizontal overflow. No JavaScript exceptions occurred in that checked flow.

A second end-to-end browser run used a temporary server with simulated AI responses: registration → question generation → five answer submissions → report scoring → text download → history → dashboard averages. Mobile dashboard and report widths were checked. The temporary mock server is not included in the application and has been stopped.

## Not verified with real provider credentials
No API key was supplied for this build. A real paid/free provider request, model availability for your account and real interview quality have not been validated. Run `python check_setup.py --live` after configuration, then complete the acceptance flow below. No claim of production security/load testing or independently validated scoring accuracy is made.

## Your live acceptance test
- [ ] Create two separate accounts; verify isolation.
- [ ] Fill `.env` and run `python check_setup.py --live`.
- [ ] Run `python check_setup.py`: it should print `Connection OK. Tables (9)` plus row counts.
- [ ] Open `intervue.sqlite3` in DB Browser for SQLite (https://sqlitebrowser.org) and confirm your new sessions appear in `interviews`, `questions`, `answers`, `evaluations` and `interview_reports`.
- [ ] Upload `sample-resume.pdf`; verify readable extracted text.
- [ ] Start a mixed interview; check five distinct resume/role-relevant questions.
- [ ] Submit two answers, leave, reopen and complete the remaining questions.
- [ ] Inspect answer-specific feedback and compare its fairness with your own judgment.
- [ ] Verify dashboard mean/best against saved scores.
- [ ] Download text report and print/save PDF; verify all answer reviews are included.
- [ ] Log out and back in; verify history persists.
- [ ] Test incorrect API key/model and quota errors without losing saved answers.
- [ ] Delete one session, then delete a disposable account.
- [ ] Before presentation, keep a successful saved report as a network-failure backup; explain that it is a previous run, not a live response.
