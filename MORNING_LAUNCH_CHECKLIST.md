# Good Morning Launch Checklist (~60 Minutes Total)

Everything that could be built offline without your personal logins is **100% done, verified, and committed cleanly (zero secrets)** inside `/Users/yashgupta/Desktop/Freelance-Kit/`.

Follow these 4 short blocks in order:

---

## Block 1 — Publish Fiverr Profile + Both Gigs (20 min)
Open `PROFILE_AND_GIGS.md` side-by-side with `https://www.fiverr.com/`.

1. **Seller Profile:** Paste Tagline, Short Bio, and 10 Skills from **Section 1**.
2. **Gig 1 — Python Analytics Automation** (**Section 2**):
   - **Cover Image:** `assets/gig1_automation_cover.png`
   - **Gig Video (`16:9`):** `demos/demo1_analytics.mp4` (`25.25s`, photorealistic lip-synced presenter + live UI + ducked music)
   - **Tiers:** Starter `\$30` (2d) · Standard `\$85` (3d) · Pro `\$180` (5d)
3. **Gig 2 — Podcast / Long Video → Captioned Shorts & Reels** (**Section 3**):
   - **Cover Image:** `assets/gig2_shorts_cover.png`
   - **Gig Video (`16:9`):** `demos/demo2_shorts_showcase.mp4` (`28.0s`, horizontal showcase playing real captioned `clip-01.mp4` inside a phone frame — zero black sidebars)
   - **Tiers:** Starter `\$25` (2d) · Standard `\$75` (3d) · Monthly Pack `\$220` (7d)
4. **Scam guard:** Ignore & block bots asking for your email or sending "order confirmation / verify card" links. Real orders **only** appear under **My Business → Orders**.

---

## Block 2 — Push Portfolio & Turn On Free GitHub Pages (10 min)
1. Create a new **public** empty repo on GitHub named `freelance-automation-kit` (do NOT initialize with README).
2. Run in Terminal:
   ```bash
   cd "/Users/yashgupta/Desktop/Freelance-Kit"
   git remote add origin https://github.com/YOUR_USERNAME/freelance-automation-kit.git
   git branch -M main
   git push -u origin main
   ```
3. On GitHub: **Settings → Pages → Source: Deploy from a branch → Branch: `main` / Folder: `/docs` → Save**.
4. Within 2 minutes your live portfolio is online at `https://YOUR_USERNAME.github.io/freelance-automation-kit/`!
   *(Tip: later swap the two `#contact` buttons in `docs/index.html` to your exact live Fiverr & Upwork URLs and `git push`.)*

---

## Block 3 — Create Upwork Profile & Send First 3 Proposals (15 min)
1. Open `https://www.upwork.com/`, paste Headline & Overview from **Section 4** of `PROFILE_AND_GIGS.md`.
2. Add your live GitHub Pages URL + upload `demo1_analytics.mp4` and `demo2_shorts_showcase.mp4` to your Upwork Portfolio.
3. Search for recent jobs (`"YouTube API"`, `"Google Sheets Python"`, `"podcast Shorts captions"`) and send 3 short proposals using the two templates in **Section 4**.

---

## Block 4 — Send Your First 3 Gift-First Creator Emails (15 min)
Open `outreach/READY_TO_SEND_EMAILS.md` (backed by 15 verified prospects in `outreach/prospects_template.csv`).

1. Run the 1-line `tools/make_gift_sample.py` command for **Prospects 1, 2, and 3** (`The SaaS Hub`, `Sweat Equity`, `Uncensored CMO`).
2. Upload each generated `clip-01.mp4` to Google Drive (*Anyone with link → Viewer*).
3. Paste the Drive link into the ready-written 3-line email and hit send.
4. Repeat **5 prospects/day** for 14 days = 70 gift samples sent with zero cold calls!
