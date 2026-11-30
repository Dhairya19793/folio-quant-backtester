# Research workspace interaction contract

The application is a local single-screen educational research tool. The run form submits a read-only analysis request, preserves input values while pending or on failure, and prevents duplicate submissions. The output identifies the completed run; edits make the existing result visibly stale until another run succeeds. Reports are temporary files generated from the successful run and downloaded by explicit link. Native dates retain platform popup behavior. No account, saved user data, destructive actions, external publishing, or payment flows are supported.

## Canonical UI Map

| Capability | Canonical owner | Source of truth | Allowed variants | Verification |
|---|---|---|---|---|
| Date | Native date input | `web/index.html` | Native popup | Browser and validation |
| Form | Research form and validation | `web/app.js` and `web_server.py` | Live ticker / saved example | `test_web.py` and browser |
| Scrollbar | Global CSS | `web/style.css` | Platform fallback | Browser |
| Feedback | Inline status and errors | `web/app.js` | Pending / success / failure | Browser |
