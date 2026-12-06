# Reporting a security problem

Where Countries Stand keeps as little about its readers as it can
([privacy notice](https://wherecountriesstand.com/privacy.html)). If you find a way to reach what it does keep, to
change what the site shows, or to get round one of its protections, please tell us privately before telling anyone
else.

## How to report

Email admin@wherecountriesstand.com. Say what you found, where, and how to see it. Please do not open a public issue
or pull request for it, and do not include other people's personal information in the report: describe where it is.

The site says the same at
[`/.well-known/security.txt`](https://wherecountriesstand.com/.well-known/security.txt).

## What happens next

- We acknowledge a report within 5 working days.
- We tell you what we found and what we will do, and tell you when it is fixed.
- We will not take legal action against anyone who reports a problem in good faith, looks only as far as is needed
  to show it, and gives us reasonable time to fix it before making it public.

There is no bug bounty: the charity that runs the site has no money for one. We are glad to thank you by name in
the change that fixes the problem, if you would like that.

## What counts

- Anything that exposes what the site keeps and does not show: a report's words or contact address, a statement's
  confirming address, a statement not yet published, the day's visitor codes, the record of each briefing or a
  backup. The site has no accounts.
- A way round the removal of something the site has removed, withdrawn or hidden on request: a withdrawn briefing,
  the question of a withdrawn briefing that the corrections page leaves out, a briefing, vote page or record hidden
  while a concern is decided, or a statement that has ended. If you are the person named, the report form on the
  [Corrections page](https://wherecountriesstand.com/corrections.html?kind=takedown#report) ("Remove a private
  person's details") is quicker, and is dealt with first.
- A way to reach the owner's commands, or the answer kept for the charity's nightly check (`/api/check`), without
  its token.
- A way to make the site show or send something it should not: script injection, a way past the content security
  policy, a request that reaches something only the owner should, or a way to have briefings written past the
  site's limits on spending.
- A secret (a key, a token, a password) in this repository or its history.

A mistake in what the site says about a country or a person is not a security problem: the Corrections page is the
place for it.

## For maintainers

- `web/site/.well-known/security.txt` is the file the site serves. Its `Expires` is a year ahead; renew it each
  year, in a pull request, and deploy. A test fails once it has passed (`tests/test_security.py`), and the charity's
  nightly family check warns 60 days before it runs out.
- CI's "secrets" job scans the repository and its history with gitleaks, and the tests for email addresses that
  could be a real person's (`scripts/check_fixtures.py`).
- The front door for every site on the shared server sets the security headers (Where MPs Stand's
  `deploy/Caddyfile`); this site sends none of its own ([docs/DEPLOY.md](docs/DEPLOY.md#measurement)).
