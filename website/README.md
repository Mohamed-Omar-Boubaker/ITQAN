# ITQAN website

This folder contains the public, static ITQAN product website. It is intentionally separate from the local React application and backend: deploying this page does not deploy model APIs, model files, or user data.

## Deploy to Vercel

1. Import `Mohamed-Omar-Boubaker/ITQAN` in Vercel.
2. Keep the Vercel project root set to the repository root.
3. Use the **Other** framework preset. The root `vercel.json` publishes only this folder as the static output directory (`website`). No build command or environment variables are required.
4. Deploy. Vercel assigns a preview URL; add a custom domain in the project settings if desired.

The page is plain HTML, CSS, and JavaScript. Edit `index.html` and `assets/` directly; each Git push to the connected branch triggers a new deployment.

## Downloads

The Windows buttons currently open the repository's GitHub Releases page. The repository's release workflow publishes `LLMForge-Windows.zip`; it does not currently create a standalone `.exe` installer. Update the button destinations if a future release changes its downloadable assets.

## Local preview

Open `index.html` in a browser, or serve this directory with any static file server. The page has no build step or package installation.
