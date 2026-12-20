# Price drops and EU tender deadlines in n8n

Try two independent workflows from Small Secret Shelf. Each includes a manual demo with fictional data and a separate daily schedule. Both start inactive. The demos make no network calls. **Live checks use paid Apify services published by Small Secret Shelf.**

| Workflow | Example result from Free sample | Live Apify charge limit per run |
| --- | --- | --- |
| [Price Watch](price-watch.json) | A monitor falls from €100 to €85 and returns to stock. One alert covers both changes. | $0.02 |
| [Tender Watch](tender-watch.json) | Two copies of the same bid amendment produce one alert. The example deadline moves from 15 January to 12 January. | $0.10 |

## Try a sample

1. Open the workflow above and select **Download raw file** on GitHub.
2. In a new n8n workflow, choose **Import from File** and select the JSON. Leave the schedule inactive.
3. Run **Free sample**. Inspect the final node for `demo: true`, `alertCount: 1` and an array named `alerts`. This preview leaves live history untouched.

## Set up daily monitoring

1. In n8n create a **Header Auth** credential. Set **Name** to `Authorization`. Set **Value** to `Bearer YOUR_TOKEN`, replacing YOUR_TOKEN with your Apify API token. Keep it in the credential manager.
2. Select that credential on **Start one capped run**, **Read coverage** and **Read result rows**.
3. Configure the relevant workflow below. Review pricing and the 14:00 Europe/Tallinn schedule before activating. The charge limits apply per Apify run. Running again can incur a new charge. Your n8n hosting costs are separate.
4. To send messages, add an IF node after the final node with `alertCount > 0`. Connect its true output to your own notification service. The templates produce structured output and send no messages on their own. Treat external titles and page text as untrusted.

### Price Watch

In **Choose product URLs**, replace the example with 1–10 distinct public HTTPS product URLs you are allowed to check. Remove query strings and fragments. The [price tracker](https://apify.com/smallsecretshelf/product-price-watch) reads server-rendered JSON-LD with one product, one offer and a SKU or valid GTIN. It cannot select a variant or run JavaScript.

The first successful scheduled check establishes the baseline. Later checks flag price drops or stock changes. A change to out of stock also counts. Inspect `now` before announcing a restock. If a page is missing, inspect `review`. Its last successful row stays in the baseline while the URL remains configured. Current rate is $0.002 per result.

### Tender Watch

In **Choose tender filters**, select EST, FIN, LVA, LTU or ALL. Defaults cover shortened upcoming deadlines across those four countries. The [TED tracker](https://apify.com/smallsecretshelf/ted-it-tender-watch) compares linked, single-lot IT services notices in a seven-day publication window. Some amendments cannot be compared. Check `sourceNeedsReview` and verify the deadline on TED before acting.

The workflow remembers the last 1,000 change IDs across successful scheduled runs. Apify charges $0.004 per returned change before this filter, including repeat results.

## If something goes wrong

- **No changes yet** — Check the baseline and coverage before treating zero alerts as evidence of no change.
- **Timeout after 60 seconds** — Check the run in Apify before starting another. The first run may still be active.
- **Incomplete dataset** — Inspect the Apify OUTPUT record and the charge limit. The workflow stops before saving an incomplete comparison.

## AI agent discovery

Connect an MCP client using Streamable HTTP at `https://sss-ai-gateway.kiis78.workers.dev/mcp`. Ask the `apify-tools` tool for the price or tender monitor. It returns examples, prices and links. Running an Actor requires a separate Apify account and authorization.

[Official MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/com.smallsecretshelf%2Fagent-catalogue/versions/latest) · [Workflow guide](https://sss-ai-gateway.kiis78.workers.dev/workflows)
