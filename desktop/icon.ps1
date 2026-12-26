# Rasterize the document and helix in app/mark.svg at each Windows icon size.
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Get-RollKontaktIconPng([int]$Size) {
    $bitmap = [Drawing.Bitmap]::new($Size, $Size)
    $g = [Drawing.Graphics]::FromImage($bitmap)
    $png = [IO.MemoryStream]::new()
    $paper = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#f5fbff'))
    $fold = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#aac8e5'))
    $edge = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#344e68'), 1.2)
    $blue = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#225d8e'), 2.0)
    $teal = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#12766e'), 1.6)
    try {
        $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.ScaleTransform($Size / 24.0, $Size / 24.0)
        $edge.LineJoin = [Drawing.Drawing2D.LineJoin]::Round
        $sheet = [Drawing.Point[]]@(
            [Drawing.Point]::new(3, 1), [Drawing.Point]::new(16, 1),
            [Drawing.Point]::new(21, 6), [Drawing.Point]::new(21, 23), [Drawing.Point]::new(3, 23)
        )
        $corner = [Drawing.Point[]]@($sheet[1], [Drawing.Point]::new(16, 6), $sheet[2])
        $g.FillPolygon($paper, $sheet)
        $g.FillPolygon($fold, $corner)
        $g.DrawPolygon($edge, $sheet)
        $g.DrawLines($edge, $corner)
        $g.DrawLine($teal, 8, 6, 14, 6)
        $g.DrawLine($teal, 10, 9, 15, 9)
        $g.DrawLine($teal, 9, 16, 15, 16)
        $g.DrawLine($teal, 7, 19, 17, 19)
        $g.DrawBezier($blue, 7, 4, 7, 12, 17, 13, 17, 20)
        $g.DrawBezier($blue, 17, 8, 15, 13, 7, 15, 7, 20)
        $bitmap.Save($png, [Drawing.Imaging.ImageFormat]::Png)
        return ,$png.ToArray()
    } finally {
        foreach ($obj in @($g, $bitmap, $png, $paper, $fold, $edge, $blue, $teal)) { $obj.Dispose() }
    }
}

# ICONDIR, one ICONDIRENTRY per image, then the PNG images. Size 0 encodes 256.
$sizes = @(16, 32, 48, 256)
$offset = 6 + 16 * $sizes.Count
$images = @{}
$writer = [IO.BinaryWriter]::new([IO.File]::Create($Path))
try {
    $writer.Write([uint16]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]$sizes.Count)
    foreach ($size in $sizes) {
        $images[$size] = Get-RollKontaktIconPng $size
        $writer.Write([byte]($size % 256))
        $writer.Write([byte]($size % 256))
        $writer.Write([uint16]0)
        $writer.Write([uint16]1)
        $writer.Write([uint16]32)
        $writer.Write([uint32]$images[$size].Length)
        $writer.Write([uint32]$offset)
        $offset += $images[$size].Length
    }
    foreach ($size in $sizes) { $writer.Write([byte[]]$images[$size]) }
} finally {
    $writer.Dispose()
}
