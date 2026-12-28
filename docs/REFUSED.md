# When the museum refuses to open

The steps named here are in "Put it online privately" in the [README](../README.md).

If the Worker is unsure about anything, it refuses to send the page and gives a one-word reason:

| Reason | What to check |
|---|---|
| `settings` | A setting is missing or mistyped, or you opened a different address |
| `login` | The request did not come through the lock. Check step 2. |
| `audience` | The tag from step 3 is wrong |
| `issuer` | The team name is wrong |
| `person` | The login has no email address. Use One-time PIN. |
| `expired` | Sign in again |
| `time` | The login has a start time that is missing or in the future. Sign in again. |
| `key` | Cloudflare's login keys could not be found. Wait a minute and try again. |
| `algorithm` | The login was not signed the way Cloudflare signs it. Sign in again. |
| `signature` | The login did not match Cloudflare's key. Sign in again. |
| `error` | The login could not be read or checked. Sign in again. |

These messages are about the page, not the login:

| Message | What to check |
|---|---|
| The page is missing | Build your museum, so that `dist` holds `index.html`, and deploy again |
| The page could not be read | Wait a minute and try again. Then deploy again. |
| Not allowed | Open the address in a browser. Other kinds of request are refused. |
| Not found | The address has something extra after the last `/`. Open the plain address. |
