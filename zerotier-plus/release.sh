#!/bin/sh
# Run after testing the final archive and pushing its source branch. No merge or device access.
set -eu
umask 077
usage() { echo 'sh release.sh --check | --publish /absolute/path/to/notes.md' >&2; exit 2; }
case ${1-} in
    --check) [ "$#" = 1 ] || usage;;
    --publish) [ "$#" = 2 ] && [ -s "$2" ] || usage; case $2 in /*) ;; *) usage;; esac;;
    *) usage;;
esac
cd "$(dirname "$0")"
repo=yufeiyohi/ac86u-plugins
v=$(cat version)
printf '%s\n' "$v" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || exit 2
tag=ztplus-v$v
asset=ztplus_${v}_hnd.tar.gz
[ -f "dist/$asset" ] && [ ! -L "dist/$asset" ] || { echo 'Build the package first' >&2; exit 1; }
sha=$(cd dist && sha256sum "$asset")
printf '%s\n%s\n' "$tag" "$sha"
[ "$1" = --publish ] || exit 0

[ -z "$(git status --porcelain)" ] || { echo 'Working tree not clean' >&2; exit 1; }
[ "$(git remote get-url origin)" = "git@github.com:$repo.git" ] || exit 1
branch=$(git symbolic-ref --short HEAD)
commit=$(git rev-parse HEAD)
remote=$(git ls-remote origin "refs/heads/$branch" "refs/tags/$tag")
[ "$remote" = "$(printf '%s\trefs/heads/%s' "$commit" "$branch")" ] || { echo 'Branch not pushed or tag already exists' >&2; exit 1; }
gh auth status >/dev/null 2>&1 || exit 1
python3 -B test_package.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cp "dist/$asset" "$work/$asset"
printf '%s\n' "$sha" > "$work/$asset.sha256"
(cd "$work" && sha256sum -c "$asset.sha256")
gh release create "$tag" --repo "$repo" --target "$commit" --title "ZeroTier Plus v$v · RT-AC86U HND" \
    --notes-file "$2" --latest "$work/$asset" "$work/$asset.sha256"
# Do not replace an existing version on verification failure. Inspect it first.
[ "$(gh api "repos/$repo/git/ref/tags/$tag" --jq .object.sha)" = "$commit" ]
gh release download "$tag" --repo "$repo" -D "$work/download" -p "$asset" -p "$asset.sha256"
(cd "$work/download" && cmp "$asset.sha256" "../$asset.sha256" && sha256sum -c "$asset.sha256" && cmp "$asset" "../$asset")
gh api "repos/$repo/releases/tags/$tag" --jq '.html_url, .assets[].browser_download_url'
