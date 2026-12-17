#!/usr/bin/env bash
# Wake the podcast workflow (mr-j-sinclair/personal_podcast_education) after this
# run delivered a new document, so its episode doesn't wait for the next cron slot.
#
#   podcast_dispatch.sh <delivered> <artifact id> <preview>
#
# Dispatches only when <delivered> is "true" (set after the new delivery was recorded
# and pushed to the state branch), <artifact id> is non-empty (the generated files
# were uploaded) and <preview> is not "true". Uses $GH_TOKEN (the repository secret
# PODCAST_DISPATCH_TOKEN). Always exits 0: a missing token or a failed dispatch is
# only a notice or warning, never a resend, and the podcast's scheduled runs still
# pick the delivery up. Same script in ISLP_Kindle_Daily and markdown_to_kindle_format.
set -uo pipefail

delivered=${1:-}
artifact_id=${2:-}
preview=${3:-}

if [[ "$preview" == "true" ]]; then
    echo "podcast dispatch: preview run; not waking the podcast"
elif [[ "$delivered" != "true" ]]; then
    echo "podcast dispatch: nothing new delivered; not waking the podcast"
elif [[ -z "$artifact_id" ]]; then
    echo "::warning::podcast dispatch: delivered, but no artifact was uploaded; not waking the podcast"
elif [[ -z "${GH_TOKEN:-}" ]]; then
    echo "::notice::PODCAST_DISPATCH_TOKEN is not set; the podcast's next scheduled run will pick this delivery up."
elif gh workflow run podcast_daily.yml -R mr-j-sinclair/personal_podcast_education \
        --ref main -f dry_run=false; then
    echo "podcast dispatch: podcast workflow woken"
else
    echo "::warning::Could not wake the podcast workflow; its next scheduled run will pick this delivery up."
fi
exit 0
