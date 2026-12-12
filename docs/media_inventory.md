# Media Inventory

- **Total media files on disk (`dataset/media/`):** 88 files
  - `.jpg`: 60 files
  - `.mp4`: 28 files
- **Ads catalog (`ads.sqlite`):** 221 rows
- **Multi-image carousel handling:** 6 rows in `ads.sqlite` (`ad_33`, `ad_36`, `ad_103`, `ad_104`, `ad_106`, `ad_153`) store multiple newline-separated (`\n`) image paths in `media_path`.
- **Text-only ads:** Some ads (e.g., `ad_59`) have an empty `media_path`.
- **Integrity check:** After splitting non-empty `media_path` values on newlines, **0** referenced files are missing from disk and **0** files on disk are unreferenced.
