# Deployment

Production for trustlesspayments.io is hosted on **HawkHost** (LiteSpeed) at `/home/trustle1/public_html`. Deploy over SSH/SFTP as the hosting account, using the dedicated Architoad SSH key and the pinned, verified host key. Pushing to GitHub does not deploy the site.

## Baseline

- **`prod-20261231`** (commit on branch `deployed-20261231`) is the production baseline from December 31, 2026.
- Every later change starts from the current `main` after this baseline has been merged. Do not deploy `46e29fe`, the earlier Batch A or Batch B branches, or any older branch: that content restores retired claims.
- `pre-batchA-20261231` and `pre-batchB-20261231` record the repository before those batches. They are historical references only and must not be deployed wholesale.

## Procedure

1. Fetch the current `main` and work on a new branch. Keep `.htaccess` in Git and preserve its existing rules.
2. Run `python3 scripts/check_claims.py` and fix every failure. Check internal links and `sitemap.xml`.
3. Compare production hashes with the last deployed record. If a target file changed unexpectedly on the server, stop and reconcile it.
4. **Back up first.** Immediately before overwriting each file, copy it to `/home/trustle1/architoad-deploy-backups/<YYYYMMDD-HHMM>-release<N>/<relative path>` (mode 700) and keep a local copy.
5. Upload only the reviewed files over SSH or SFTP. Never use `--delete` or replace the whole document root. Keep files at 644 and directories at 755. Do not upload `DEPLOYMENT.md`, `scripts/`, or `.github/`.
6. Verify server hashes and check public pages with a cache-busting query. Change redirects only in a separate, immediately tested release.
7. If anything fails, restore the affected files from that release's backup. For Git history, use a new revert commit and run the claims check before deploying or pushing the result; never force-push.

Do not change escrow payment logic, wallet behavior, financial operations, `cgi-bin`, `.well-known`, mail, databases, or cPanel settings as part of a website deployment.

## Files outside Git

The zip archives previously in the document root were moved to `/home/trustle1/architoad-private-archives/` and are never committed. Hosting metadata, `.well-known`, and retired production-only legacy pages remain on the server only; a verified full backup holds them. Some older legacy pages were already tracked before this baseline. They remain tracked for history, and their `.htaccess` redirects must stay in place.

The claims checker covers text pages. Older PDFs are preserved historical documents and are not scanned.

## Known wording to correct

`trust/how-funds-move/index.html` on the baseline still says: "Applicable platform fees are separated and routed according to the published economic model." The checker reports this exact sentence as a warning. Replace it with the current rule in the next content release: the client pays a 5.89% fee on top, and the proceeds support business operations only. Then remove the warning exception.
