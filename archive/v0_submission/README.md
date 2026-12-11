# Archived v0 submission inputs

This directory is an immutable reference copy of the pre-revision manuscript
inputs. It is not the source for new manuscripts or scientific claims. The
third-party HLP paper PDF is intentionally excluded.

Verify the archive from the repository root with:

```powershell
Get-Content archive\v0_submission\SHA256SUMS | ForEach-Object {
    if ($_ -match '^([0-9a-f]{64})\s+\*?(.+)$') {
        $actual = (Get-FileHash "archive\v0_submission\$($Matches[2])" -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $Matches[1]) { throw "Checksum mismatch: $($Matches[2])" }
    }
}
```

`SHA256SUMS` records the 19 copied source, bibliography, class, generated-table,
provenance, and figure files; the manifest does not checksum itself.
