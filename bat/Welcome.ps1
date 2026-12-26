# WPF is part of Windows. No downloaded interpreter is needed to show setup.
Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName System.Windows.Forms
$xaml = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'Setup.xaml'))
$window = [Windows.Markup.XamlReader]::Parse($xaml)
$window.MaxHeight = [Math]::Max(372, [Windows.SystemParameters]::WorkArea.Height - 12)
$window.MaxWidth = [Math]::Max(470, [Windows.SystemParameters]::WorkArea.Width - 12)
$view = @{}
foreach ($control in ([xml]$xaml).SelectNodes('//*[@Name]')) {
    $view[$control.Name] = $window.FindName($control.Name)
}
# Decode the installer image eagerly so the download folder can be removed.
$art = [Windows.Media.Imaging.BitmapImage]::new()
$art.BeginInit()
$art.CacheOption = 'OnLoad'
$art.UriSource = [uri]::new((Join-Path $PSScriptRoot 'AscendNX.png'))
$art.EndInit()
$art.Freeze()
$view.Mark.Source = $art
$window.Icon = $art
$view.Folder.Text = $settings.Destination
$view.Desktop.IsChecked = -not $settings.NoDesktop
$view.Offline.IsChecked = $settings.Offline
$view.Offline.IsEnabled = -not $settings.Offline
$session = @{ Page = 'Choices'; ExitCode = 0; Job = $null; State = $null; Handle = $null }
$clock = [Windows.Threading.DispatcherTimer]::new()
$clock.Interval = [timespan]::FromMilliseconds(180)
$runtimeInfo = & (Join-Path (Split-Path $PSScriptRoot -Parent) 'runtime\setup.ps1') -Details

function Update-SourceLabel {
    $local = Join-Path (Split-Path $PSScriptRoot -Parent) '.runtime'
    $folder = $view.Folder.Text
    $archive = $runtimeInfo.Package + '.7z'
    $cached = [IO.File]::Exists("$local\$archive") -or [IO.File]::Exists("$PSScriptRoot\$archive") -or
        [IO.File]::Exists("$folder\.runtime\$archive")
    if ([IO.File]::Exists("$local\offline-only") -or [IO.File]::Exists("$folder\.runtime\offline-only")) {
        $view.Offline.IsChecked = $true
        $view.Offline.IsEnabled = $false
    } else { $view.Offline.IsEnabled = -not $settings.Offline }
    if ($cached) {
        $view.SourceTitle.Text = 'Local runtime found'
        $view.SourceInfo.Text = 'Setup will verify the existing FreeCAD 26.3 archive and use it offline. Allow 3 GB for a new installation.'
    } elseif ($view.Offline.IsChecked) {
        $view.SourceTitle.Text = 'A local archive is needed'
        $view.SourceInfo.Text = "Place $archive in the bat folder, then install. No network download will be attempted."
    } else {
        $view.SourceTitle.Text = 'Automatic download'
        $view.SourceInfo.Text = 'Setup downloads FreeCAD 26.3 from GitHub (361 MB) and checks the file before use. Allow 3 GB of free space.'
    }
}

function Set-SetupPage([string]$Page, [string]$Message = '') {
    $session.Page = $Page
    foreach ($name in 'Choices','Progress','Problem','Done') {
        $view[$name].Visibility = if ($name -eq $Page) { 'Visible' } else { 'Collapsed' }
    }
    $view.Primary.Visibility = 'Visible'
    $view.Cancel.Content = 'Cancel'
    $view.Cancel.IsEnabled = $true
    $view.Body.ScrollToTop()
    switch ($Page) {
        'Choices' {
            $view.Stage.Text = 'Windows x64'
            $view.Heading.Text = 'Install Ascend NX'
            $view.Intro.Text = 'Setup includes the app, example models and everything needed to work offline. You can install under your own Windows account.'
            $view.Primary.Content = 'Install'
            if ($settings.LinkHere) {
                $view.Heading.Text = 'Link this working copy'
                $view.Intro.Text = 'Create a desktop shortcut that follows this copy of the project. Keep its folder in place to retain your settings and local examples.'
                $view.FolderLabel.Text = 'Working folder'
                $view.Folder.IsReadOnly = $true
                $view.Browse.Visibility = 'Collapsed'
                $view.Desktop.IsChecked = $true
                $view.Desktop.IsEnabled = $false
                $view.Primary.Content = 'Create shortcut'
            }
            Update-SourceLabel
        }
        'Progress' {
            $view.Heading.Text = 'Setting up your workspace'
            $view.Stage.Text = 'Installing'
            $view.Intro.Text = 'You can continue using your computer. Please keep the installation files in place until setup finishes.'
            $view.ActionText.Text = 'Preparing the installation'
            $view.Bar.Value = 0
            $view.Primary.Visibility = 'Collapsed'
            $view.Hint.Text = 'Progress follows installation steps.'
            $view.Info.Text = 'Setup will open and close a practice assembly in a temporary profile before it saves the launcher.'
        }
        'Problem' {
            $view.Heading.Text = 'Setup needs attention'
            $view.Stage.Text = 'Check the details'
            $view.Primary.Content = 'Back to setup'
            $view.Cancel.Content = 'Close'
            $view.Intro.Text = 'Review the message below, then correct the problem and try again.'
            $view.ErrorText.Text = $Message
            $session.ExitCode = 1
        }
        'Done' {
            $view.Heading.Text = 'Your workspace is ready'
            $view.Stage.Text = 'Installed'
            $view.Intro.Text = if ($session.State.Result.Desktop) {
                'The Ascend NX desktop shortcut opens a blank design. Start there or try the editable assembly below.'
            } else {
                'Use the Ascend NX shortcut in the installation folder to start a design. You can also try the assembly below.'
            }
            $view.Location.Text = 'Application folder   ' + $session.State.Result.Root
            $view.Cancel.Content = 'Close'
            $view.Primary.Content = 'Open Ascend NX'
            $session.ExitCode = 0
        }
    }
}

function Start-Setup {
    $path = $view.Folder.Text.Trim()
    if ($path -notmatch '^[A-Za-z]:[\\/]') { Set-SetupPage Problem 'Choose a full path on a local drive.'; return }
    $session.State = [hashtable]::Synchronized(@{ Cancel = $false; Step = $null; Result = $null })
    $session.Elapsed = [Diagnostics.Stopwatch]::StartNew()
    $options = $settings.Clone()
    $options.Destination = $path
    $options.Offline = [bool]$view.Offline.IsChecked
    $options.NoDesktop = -not $view.Desktop.IsChecked
    $options.State = $session.State
    Set-SetupPage Progress
    try {
        $session.Job = [powershell]::Create()
        [void]$session.Job.AddCommand($engine).AddParameters($options)
        $session.Handle = $session.Job.BeginInvoke()
        $clock.Start()
    } catch {
        if ($session.Job) { $session.Job.Dispose() }
        Set-SetupPage Problem $_.Exception.Message
    }
}

function Update-Setup {
    $step = $session.State.Step
    if ($null -ne $step -and -not $session.State.Cancel) {
        $view.ActionText.Text = $step.Text
        $view.Bar.Value = $step.Percent
        $phase = if ($step.Percent -lt 38) { '1 of 4   /   Prepare files' }
            elseif ($step.Percent -lt 78) { '2 of 4   /   Set up the CAD runtime' }
            elseif ($step.Percent -lt 96) { '3 of 4   /   Check the application' }
            else { '4 of 4   /   Save launcher' }
        $view.Hint.Text = $phase + '     ' + $session.Elapsed.Elapsed.ToString('mm\:ss') + ' elapsed'
        $view.Info.Text = if ($step.Percent -lt 78) {
            'After verification, setup will open and close a practice assembly in a separate profile. Your existing projects and preferences stay in place.'
        } else {
            'After setup, try the Guide assembly or open a blank design. First steps shows how to create, resize and save a part.'
        }
        if ($step.Percent -ge 96) { $view.Cancel.IsEnabled = $false }
    }
    if (-not $session.Handle.IsCompleted) { return }
    $clock.Stop()
    try {
        [void]$session.Job.EndInvoke($session.Handle)
        if (-not $session.State.Result) {
            if ($session.Job.Streams.Error.Count) { throw $session.Job.Streams.Error[0].Exception.Message }
            throw 'The installation stopped before the launcher was ready.'
        }
        Set-SetupPage Done
    } catch {
        if ($session.State.Cancel) {
            $session.ExitCode = 0
            Set-SetupPage Choices
        } else {
            Set-SetupPage Problem $_.Exception.GetBaseException().Message
        }
    } finally {
        $session.Job.Dispose()
        $session.Job = $null
    }
}

function Stop-Setup {
    if ($session.Page -ne 'Progress') { $window.Close(); return }
    if ($view.Cancel.IsEnabled) {
        $session.State.Cancel = $true
        $view.Cancel.IsEnabled = $false
        $view.ActionText.Text = 'Stopping after the current step'
        $view.Hint.Text = 'Already verified files can be reused next time.'
    }
}

function Open-Workspace([switch]$Guide) {
    try {
        $installed = $session.State.Result
        $start = [Diagnostics.ProcessStartInfo]::new()
        $start.FileName = $installed.Launcher
        $start.Arguments = '-I -B -X utf8 "' + $installed.Entry + '"'
        if ($Guide) { $start.Arguments += ' --guide' }
        $start.WorkingDirectory = $installed.App
        $start.UseShellExecute = $false
        [void][Diagnostics.Process]::Start($start)
        $window.Close()
    } catch { Set-SetupPage Problem $_.Exception.Message }
}

$clock.Add_Tick({ Update-Setup })
$window.Add_Closing({ param($sender, $eventArgs)
    if ($session.Page -eq 'Progress') { $eventArgs.Cancel = $true; Stop-Setup }
})
$window.Add_PreviewKeyDown({ param($sender, $eventArgs)
    if ($eventArgs.Key -eq 'Escape') { $eventArgs.Handled = $true; Stop-Setup }
})
$view.Cancel.Add_Click({ Stop-Setup })
$view.Primary.Add_Click({
    switch ($session.Page) {
        'Choices' { Start-Setup }
        'Problem' { Set-SetupPage Choices }
        'Done' { Open-Workspace }
    }
})
$view.Guide.Add_Click({ Open-Workspace -Guide })
$view.Help.Add_Click({
    $helpPath = if ($session.Page -eq 'Done') { Join-Path $session.State.Result.App 'bat\GettingStarted.html' }
                else { Join-Path $PSScriptRoot 'GettingStarted.html' }
    Start-Process -FilePath $helpPath
})
$view.Browse.Add_Click({
    $dialog = [Windows.Forms.FolderBrowserDialog]::new()
    try {
        $dialog.Description = 'Choose an empty folder for Ascend NX, or an earlier Ascend NX installation.'
        $dialog.SelectedPath = $view.Folder.Text
        if ($dialog.ShowDialog() -eq 'OK') { $view.Folder.Text = $dialog.SelectedPath }
    } finally { $dialog.Dispose() }
})
$view.Offline.Add_Click({ Update-SourceLabel })
$view.Folder.Add_TextChanged({ Update-SourceLabel })
Set-SetupPage Choices
