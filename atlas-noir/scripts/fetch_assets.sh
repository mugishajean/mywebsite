#!/usr/bin/env bash
# Re-download the large public-domain data that is not committed to git.
# Natural Earth (public domain): 1:10m land/coastline/rivers, 1:50m shaded relief.
set -euo pipefail
cd "$(dirname "$0")/../assets/src"
mkdir -p ne/shp ne/sr
base=https://naturalearth.s3.amazonaws.com
for f in 10m_cultural/ne_10m_admin_0_countries 10m_physical/ne_10m_coastline 10m_physical/ne_10m_rivers_lake_centerlines 10m_physical/ne_10m_land 50m_raster/SR_50M; do
  z="ne/$(basename "$f").zip"
  [ -f "$z" ] || curl -fsS --retry 3 -o "$z" "$base/$f.zip"
done
for z in ne/ne_10m_*.zip; do unzip -oq "$z" -d ne/shp; done
unzip -oq ne/SR_50M.zip -d ne/sr
echo "Natural Earth data ready in assets/src/ne"
