$ErrorActionPreference = "Stop"

$repoPath = "D:/.projects_disk_D/.auto_hotkey"
$remoteUrl = "https://github.com/discowolfa/layout_fixer.git"

Set-Location $repoPath

git -c safe.directory=$repoPath remote set-url origin $remoteUrl
git -c safe.directory=$repoPath status -sb
git -c safe.directory=$repoPath push -u origin main

