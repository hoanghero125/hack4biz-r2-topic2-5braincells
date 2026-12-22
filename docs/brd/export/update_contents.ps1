# Opens a .docx in its own Word instance, updates the table of contents and all fields, saves it in the current
# format, saves the PDF beside it and prints the page count on the last line. Never attaches to a Word the user has open; on any error the
# document is closed without saving.
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application   # always a new instance; if it cannot be created, that error is the one shown
$doc = $null
try {
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $doc = $word.Documents.Open($Path)
  if ($doc.CompatibilityMode -lt 15) { $doc.SetCompatibilityMode(15) }
  $doc.Repaginate()
  $doc.Fields.Update() | Out-Null
  foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
  $doc.Repaginate()
  # A table row may split across pages only when both parts are substantial. Word has no such setting, so after the
  # layout is known each row that splits into a part of under 6 lines, or a tail under a third of the row, is
  # marked "do not split" and the pages are laid out again (at most three rounds). A row of 18 lines or more is
  # never marked: moving it whole would leave the page before it mostly empty.
  function Page($pos) { $doc.Range($pos, $pos).Information(3) }
  function Lines($from, $to) { if ($to -le $from) { 0 } else { $doc.Range($from, $to).ComputeStatistics(1) } }
  for ($round = 0; $round -lt 3; $round++) {
    $marked = 0
    foreach ($tbl in $doc.Tables) {
      foreach ($row in $tbl.Rows) {
        if ($row.HeadingFormat -or -not $row.AllowBreakAcrossPages) { continue }
        $first = $row.Range.Start
        $startPage = Page $first
        if ((Page ($row.Range.End - 1)) -eq $startPage) { continue }
        $head = 0; $tail = 0
        foreach ($cell in $row.Cells) {
          $cs = $cell.Range.Start; $ce = $cell.Range.End - 1
          if ($ce - $cs -lt 150) { continue }   # a short cell is not what makes the row tall
          if ((Page $ce) -eq $startPage) { $head = [Math]::Max($head, (Lines $cs $ce)); continue }
          $lo = $cs; $hi = $ce   # the first character on a later page, to within a line (about 40 characters)
          while ($hi - $lo -gt 40) { $mid = [int](($lo + $hi) / 2); if ((Page $mid) -gt $startPage) { $hi = $mid } else { $lo = $mid } }
          $head = [Math]::Max($head, (Lines $cs $lo)); $tail = [Math]::Max($tail, (Lines $hi $ce))
        }
        if (($head + $tail) -lt 18 -and ($head -lt 6 -or $tail -lt 6 -or 3 * $tail -lt ($head + $tail))) { $row.AllowBreakAcrossPages = $false; $marked++ }
      }
    }
    [Console]::Error.WriteLine("round $($round + 1): $marked rows set not to split")
    if ($marked -eq 0) { break }
    $doc.Repaginate()
  }
  # The row loop moved the pages, so the contents and every field are updated last, until nothing changes any more.
  for ($i = 0; $i -lt 5; $i++) {
    $doc.Repaginate()
    $before = ($doc.TablesOfContents | ForEach-Object { $_.Range.Text }) -join ""
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Repaginate()
    $after = ($doc.TablesOfContents | ForEach-Object { $_.Range.Text }) -join ""
    if ($before -eq $after) { break }
  }
  # The fonts travel in the file, whole, so it looks the same and can be edited on a machine without them.
  $doc.EmbedTrueTypeFonts = $true
  $doc.SaveSubsetFonts = $false
  $doc.DoNotEmbedSystemFonts = $false
  $pages = $doc.ComputeStatistics(2)   # wdStatisticPages
  $doc.Save()
  $doc.ExportAsFixedFormat([IO.Path]::ChangeExtension($Path, ".pdf"), 17, $false, 0, 0, 1, 1, 0, $true, $true, 1)   # PDF with bookmarks
  $doc.Close(0)
  $doc = $null
  Write-Output $pages
} catch {
  if ($doc -ne $null) { $doc.Close(0) }
  throw
} finally {
  $word.Quit()
}
