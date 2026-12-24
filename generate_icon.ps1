Add-Type -AssemblyName System.Drawing

function Create-ShieldIcon {
    param([int]$size)
    $bmp = New-Object System.Drawing.Bitmap($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.Clear([System.Drawing.Color]::Transparent)

    $scale = [float]$size / 256.0

    # 1. 绘制现代圆角方形外框背景 (Deep Dark Slate: #0f172a with subtle glowing border)
    $rectPath = New-Object System.Drawing.Drawing2D.GraphicsPath
    $margin = [float](8.0 * $scale)
    $rSize = [float]($size - 2.0 * $margin)
    $radius = [float](48.0 * $scale)
    $d = [float]($radius * 2.0)

    $rectPath.AddArc($margin, $margin, $d, $d, [float]180, [float]90)
    $rectPath.AddArc([float]($margin + $rSize - $d), $margin, $d, $d, [float]270, [float]90)
    $rectPath.AddArc([float]($margin + $rSize - $d), [float]($margin + $rSize - $d), $d, $d, [float]0, [float]90)
    $rectPath.AddArc($margin, [float]($margin + $rSize - $d), $d, $d, [float]90, [float]90)
    $rectPath.CloseFigure()

    # 背景渐变 (#0f172a -> #1e293b)
    $bgBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.PointF([float]0, [float]0)),
        (New-Object System.Drawing.PointF([float]0, [float]$size)),
        [System.Drawing.Color]::FromArgb(255, 15, 23, 42),
        [System.Drawing.Color]::FromArgb(255, 30, 41, 59)
    )
    $g.FillPath($bgBrush, $rectPath)
    $bgBrush.Dispose()

    # 外发光边框 (#38bdf8 Cyan 渐变)
    $borderPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(220, 56, 189, 248), [float](5.0 * $scale))
    $g.DrawPath($borderPen, $rectPath)
    $borderPen.Dispose()
    $rectPath.Dispose()

    # 2. 绘制极简现代盾牌轮廓 (Shield)
    $shieldPath = New-Object System.Drawing.Drawing2D.GraphicsPath
    
    $ptTop = New-Object System.Drawing.PointF([float](128.0 * $scale), [float](44.0 * $scale))
    $ptTopR = New-Object System.Drawing.PointF([float](200.0 * $scale), [float](64.0 * $scale))
    $ptBottom = New-Object System.Drawing.PointF([float](128.0 * $scale), [float](212.0 * $scale))
    $ptTopL = New-Object System.Drawing.PointF([float](56.0 * $scale), [float](64.0 * $scale))

    $pControlR1 = New-Object System.Drawing.PointF([float](200.0 * $scale), [float](150.0 * $scale))
    $pControlR2 = New-Object System.Drawing.PointF([float](165.0 * $scale), [float](190.0 * $scale))
    $pControlL1 = New-Object System.Drawing.PointF([float](91.0 * $scale), [float](190.0 * $scale))
    $pControlL2 = New-Object System.Drawing.PointF([float](56.0 * $scale), [float](150.0 * $scale))

    $shieldPath.AddLine($ptTop, $ptTopR)
    $shieldPath.AddBezier($ptTopR, $pControlR1, $pControlR2, $ptBottom)
    $shieldPath.AddBezier($ptBottom, $pControlL1, $pControlL2, $ptTopL)
    $shieldPath.CloseFigure()

    # 盾牌渐变填充 (#0284c7 -> #38bdf8)
    $shieldBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.PointF([float]0, [float](44.0 * $scale))),
        (New-Object System.Drawing.PointF([float]0, [float](212.0 * $scale))),
        [System.Drawing.Color]::FromArgb(255, 2, 132, 199),
        [System.Drawing.Color]::FromArgb(255, 56, 189, 248)
    )
    $g.FillPath($shieldBrush, $shieldPath)
    $shieldBrush.Dispose()

    # 盾牌高亮描边
    $shieldPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 255, 255, 255), [float](3.5 * $scale))
    $g.DrawPath($shieldPen, $shieldPath)
    $shieldPen.Dispose()
    $shieldPath.Dispose()

    # 3. 绘制中心 SVN / 守护安全对勾 (Minimalist Checkmark Motif)
    $checkPath = New-Object System.Drawing.Drawing2D.GraphicsPath
    $pt1 = New-Object System.Drawing.PointF([float](92.0 * $scale), [float](126.0 * $scale))
    $pt2 = New-Object System.Drawing.PointF([float](118.0 * $scale), [float](154.0 * $scale))
    $pt3 = New-Object System.Drawing.PointF([float](168.0 * $scale), [float](100.0 * $scale))

    $checkPath.AddLine($pt1, $pt2)
    $checkPath.AddLine($pt2, $pt3)

    $checkPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 255, 255, 255), [float](14.0 * $scale))
    $checkPen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $checkPen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $checkPen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.DrawPath($checkPen, $checkPath)
    $checkPen.Dispose()
    $checkPath.Dispose()

    # 顶部微型点缀光芒
    $dotBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 255, 255, 255))
    $dotSize = [float](8.0 * $scale)
    $g.FillEllipse($dotBrush, [float](128.0*$scale - $dotSize/2.0), [float](58.0*$scale - $dotSize/2.0), $dotSize, $dotSize)
    $dotBrush.Dispose()

    $g.Dispose()
    return $bmp
}

# 生成主高分辨率 PNG
$mainBmp = Create-ShieldIcon 256
$mainBmp.Save("$PSScriptRoot\app_icon.png", [System.Drawing.Imaging.ImageFormat]::Png)

# 转换为标准多分辨率 Windows .ico 文件
$sizes = @(256, 128, 64, 48, 32, 16)
$icoBytesList = [System.Collections.Generic.List[byte[]]]::new()
$icoStream = [System.IO.MemoryStream]::new()
$writer = [System.IO.BinaryWriter]::new($icoStream)

# 1. ICONDIR Header: Reserved(2), Type(2, 1 for ICO), Count(2)
$writer.Write([UInt16]0)
$writer.Write([UInt16]1)
$writer.Write([UInt16]$sizes.Count)

$offset = 6 + (16 * $sizes.Count)

foreach ($s in $sizes) {
    $bmp = Create-ShieldIcon $s
    $pngStream = [System.IO.MemoryStream]::new()
    $bmp.Save($pngStream, [System.Drawing.Imaging.ImageFormat]::Png)
    $pngBytes = $pngStream.ToArray()
    $bmp.Dispose()
    $pngStream.Dispose()
    $icoBytesList.Add($pngBytes)

    # ICONDIRENTRY: Width, Height, Colors, Reserved, Planes, BPP, BytesInRes, Offset
    $wByte = if ($s -ge 256) { [byte]0 } else { [byte]$s }
    $hByte = if ($s -ge 256) { [byte]0 } else { [byte]$s }
    $writer.Write($wByte)
    $writer.Write($hByte)
    $writer.Write([byte]0)
    $writer.Write([byte]0)
    $writer.Write([UInt16]1)
    $writer.Write([UInt16]32)
    $writer.Write([UInt32]$pngBytes.Length)
    $writer.Write([UInt32]$offset)

    $offset += $pngBytes.Length
}

foreach ($bytes in $icoBytesList) {
    $writer.Write($bytes)
}

[System.IO.File]::WriteAllBytes("$PSScriptRoot\app_icon.ico", $icoStream.ToArray())
$writer.Dispose()
$icoStream.Dispose()
$mainBmp.Dispose()

Write-Output "SUCCESS: app_icon.ico and app_icon.png created cleanly!"
