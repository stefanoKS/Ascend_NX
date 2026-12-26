# Run with Windows PowerShell -STA. All shortcuts use a disposable desktop.
param([switch]$Full)
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$checks = Join-Path $temp ('Ascend-setup-' + [guid]::NewGuid().ToString('N'))
$repo = Join-Path $checks 'Source copy'
$desktop = Join-Path $checks 'My Desktop'
$target = Join-Path $checks 'Programs (local) & CAD\Ascend NX'
$installer = Join-Path $project 'bat\Install.bat'
$shortcut = Join-Path $desktop 'Ascend NX.lnk'
$pin = & (Join-Path $project 'runtime\setup.ps1') -Details
$archive = $pin.Package + '.7z'
$ps = Join-Path ([Environment]::GetFolderPath('System')) 'WindowsPowerShell\v1.0\powershell.exe'
$env:PSModulePath = Join-Path ([Environment]::GetFolderPath('System')) 'WindowsPowerShell\v1.0\Modules'

function Assert-InstallCheck($Condition, [string]$Name) {
    if (-not $Condition) { throw "Failed check. $Name" }
    Write-Host "Passed  $Name"
}

function Expect-Rejection([string]$Reason) {
    # Windows PowerShell treats deliberately captured native stderr as an error.
    $ErrorActionPreference = 'Continue'
    $output = & $ps -NoProfile -STA -ExecutionPolicy Bypass -File "$repo\bat\setup\Setup.ps1" -Quiet -Offline -Destination $target -DesktopDirectory $desktop 2>&1
    $exitCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    Assert-InstallCheck ($exitCode -ne 0 -and "$output" -match $Reason) $Reason
}

function Test-InstalledLaunch([string]$Case, [string]$Parameters) {
    $tempLink = Join-Path $desktop "test-$Case.lnk"
    Copy-Item -LiteralPath $shortcut -Destination $tempLink
    $link = $shell.CreateShortcut($tempLink)
    $link.Arguments = $link.Arguments + ' --smoke-test ' + $Parameters
    $link.Save()
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $tempLink
    $start.UseShellExecute = $true
    $start.WindowStyle = 'Hidden'
    $process = [Diagnostics.Process]::Start($start)
    if ($null -eq $process) { throw 'No launcher process.' }
    try {
        if (-not $process.WaitForExit(120000)) { $process.Kill(); throw 'Shortcut launch timeout.' }
        Assert-InstallCheck ($process.ExitCode -eq 0) "Windows shortcut opens $Case"
    } finally { $process.Dispose() }
}

if (Test-Path -LiteralPath $checks) { throw 'A fresh test directory is required.' }
[void][IO.Directory]::CreateDirectory($checks)
try {
    foreach ($folder in 'bat\setup','runtime','src\core','src\ui') {
        [void][IO.Directory]::CreateDirectory((Join-Path $repo $folder))
    }
    [void][IO.Directory]::CreateDirectory($desktop)
    foreach ($name in 'src\core\product.py','src\ui\main.py','runtime\setup.ps1') {
        Copy-Item -LiteralPath (Join-Path $project $name) -Destination (Join-Path $repo $name)
    }
    foreach ($item in Get-ChildItem -LiteralPath (Join-Path $project 'bat') -File) {
        if ($item.Extension -in '.ps1','.py','.pyw','.bat','.png','.ico','.xaml','.html') {
            Copy-Item -LiteralPath $item.FullName -Destination (Join-Path $repo 'bat')
        }
    }
    foreach ($item in Get-ChildItem -LiteralPath (Join-Path $project 'bat\setup') -File) {
        Copy-Item -LiteralPath $item.FullName -Destination (Join-Path $repo 'bat\setup')
    }
    $engine = Join-Path $repo 'bat\setup\Install-Core.ps1'
    $settings = @{Destination=$target; DesktopDirectory=$desktop; NoDesktop=$false; Offline=$true; LinkHere=$false}
    $state = [hashtable]::Synchronized(@{Cancel=$true})
    $cancelled = $false
    try { & $engine @settings -State $state } catch [OperationCanceledException] { $cancelled = $true }
    Assert-InstallCheck ($cancelled -and -not (Test-Path -LiteralPath $target)) 'cancel before any files are written'
    $shell = New-Object -ComObject WScript.Shell
    $unrelated = $shell.CreateShortcut($shortcut)
    $unrelated.TargetPath = $ps
    $unrelated.Description = 'Different product'
    $unrelated.Save()
    $original = [IO.File]::ReadAllBytes($shortcut)
    Expect-Rejection 'Another shortcut'
    Assert-InstallCheck ([Linq.Enumerable]::SequenceEqual($original,[IO.File]::ReadAllBytes($shortcut))) 'unrelated link unchanged'
    [IO.File]::Delete($shortcut)
    [void][IO.Directory]::CreateDirectory($target)
    $personal = Join-Path $target 'my drawing.txt'
    [IO.File]::WriteAllText($personal,'unchanged')
    Expect-Rejection 'empty folder'
    Assert-InstallCheck ([IO.File]::ReadAllText($personal) -eq 'unchanged') 'unrelated destination preserved'
    [IO.File]::Delete($personal)
    Expect-Rejection 'No download was attempted'
    $bad = Join-Path $repo "bat\$archive"
    [IO.File]::WriteAllText($bad,'corrupt test input')
    Expect-Rejection 'failed its checksum'
    Assert-InstallCheck (-not [IO.File]::Exists($shortcut) -and
        -not [IO.File]::Exists("$target\.runtime\$archive") -and
        -not [IO.Directory]::Exists("$target\.runtime\$($pin.Package)") -and
        [IO.Directory]::GetFiles("$target\.runtime",'*.part').Length -eq 0) 'bad archive leaves no launcher, extraction or partial file'
    [IO.File]::Delete($bad)

    . (Join-Path $repo 'bat\setup\Welcome.ps1')
    Assert-InstallCheck ($session.Page -eq 'Choices' -and $view.Desktop.IsChecked -and $view.Offline.IsChecked) 'onboarding opens with offline and shortcut choices'
    $view.Folder.Text = 'relative-path'
    Start-Setup
    Assert-InstallCheck ($session.Page -eq 'Problem' -and $view.ErrorText.Text) 'invalid path shows a recoverable message'
    $view.Primary.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Button]::ClickEvent))
    Assert-InstallCheck ($session.Page -eq 'Choices') 'back restores the choices'
    $view.Folder.Text = $target
    Start-Setup
    $limit = [datetime]::UtcNow.AddSeconds(20)
    while ($session.Page -eq 'Progress' -and [datetime]::UtcNow -lt $limit) {
        Start-Sleep -Milliseconds 50
        Update-Setup
    }
    Assert-InstallCheck ($session.Page -eq 'Problem' -and $view.ErrorText.Text -match 'No download was attempted') 'background failure reaches the welcome window'
    $window.Close()

    if ($Full) {
        & $installer -Offline -Quiet -Destination $target -DesktopDirectory $desktop
        Assert-InstallCheck ($LASTEXITCODE -eq 0 -and [IO.File]::Exists($shortcut)) 'offline install in a fresh folder'
        $first = $shell.CreateShortcut($shortcut)
        Assert-InstallCheck ($first.TargetPath -eq "$target\.runtime\$($pin.Package)\bin\pythonw.exe" -and
            $first.WorkingDirectory.StartsWith("$target\app\") -and
            $first.Arguments -eq ('-I -B -X utf8 "' + $first.WorkingDirectory + '\bat\Launch.pyw"') -and
            ($first.IconLocation -replace ',\s*0$','') -eq ($first.WorkingDirectory + '\bat\AscendNX.ico')) 'console-free target, arguments, working folder and icon'
        Test-InstalledLaunch 'Model' ''
        Test-InstalledLaunch 'Guide' '--guide'
        Test-InstalledLaunch 'Training arm' '--ur10e'
        Test-InstalledLaunch 'STEP' '"examples\Guide.step"'
        Assert-InstallCheck (-not [IO.Directory]::Exists("$target\.runtime\profile")) 'launch checks isolate settings'
        [void][IO.Directory]::CreateDirectory("$target\.runtime\profile")
        [IO.File]::WriteAllText("$target\.runtime\profile\preference.txt",'preserve')
        $first.IconLocation = "$ps,0"
        $first.Save()
        & $installer -Offline -Quiet -Destination $target -DesktopDirectory $desktop
        Assert-InstallCheck ($LASTEXITCODE -eq 0 -and [IO.Directory]::GetDirectories("$target\app").Length -eq 1 -and
            [IO.File]::ReadAllText("$target\.runtime\profile\preference.txt") -eq 'preserve') 'repeat install reuses build and keeps profile'
        $restored = $shell.CreateShortcut($shortcut)
        Assert-InstallCheck (($restored.IconLocation -replace ',\s*0$','') -eq ($restored.WorkingDirectory + '\bat\AscendNX.ico') -and
            [IO.Directory]::GetFiles($desktop,'.ascend-*').Length -eq 0) 'repair restores the installed icon without temporary files'
        [IO.File]::Delete($shortcut)
        & $installer -Offline -Quiet -NoDesktop -Destination $target -DesktopDirectory $desktop
        Assert-InstallCheck ($LASTEXITCODE -eq 0 -and -not [IO.File]::Exists($shortcut) -and
            [IO.File]::Exists("$target\Ascend NX.lnk")) 'only the installation-folder launcher remains when desktop creation is off'
        $shortcut = Join-Path $target 'Ascend NX.lnk'
        Test-InstalledLaunch 'Folder shortcut' '--guide'
    }
} finally {
    $resolved = (Resolve-Path -LiteralPath $checks).Path
    if ($resolved -ne $checks -or [IO.Path]::GetDirectoryName($resolved) -ne $temp.TrimEnd('\') -or
            [IO.Path]::GetFileName($resolved) -notmatch '^Ascend-setup-[0-9a-f]{32}$') {
        throw 'Unrecognized temporary directory. Cleanup stopped.'
    }
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
