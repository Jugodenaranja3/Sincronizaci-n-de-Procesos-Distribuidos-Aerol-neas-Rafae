param(
    [switch]$RunValidations,
    [switch]$AllowMissingPassengers,
    [switch]$NoCloneNode2FromNode1,
    [switch]$PersistPgPathUser,
    [switch]$DryRun,
    [string]$PythonExe = ""
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host "[fast-load] $Message" -ForegroundColor Cyan
}

function Test-PgToolsAvailable {
    $pgDump = Get-Command pg_dump -ErrorAction SilentlyContinue
    $pgRestore = Get-Command pg_restore -ErrorAction SilentlyContinue
    return ($null -ne $pgDump -and $null -ne $pgRestore)
}

function Resolve-PgBinPath {
    $roots = @(
        "C:\Program Files\PostgreSQL",
        "C:\Program Files (x86)\PostgreSQL"
    )

    $candidates = @()
    foreach ($root in $roots) {
        if (-not (Test-Path $root)) {
            continue
        }

        $dirs = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue
        foreach ($dir in $dirs) {
            $bin = Join-Path $dir.FullName "bin"
            $dump = Join-Path $bin "pg_dump.exe"
            $restore = Join-Path $bin "pg_restore.exe"
            if ((Test-Path $dump) -and (Test-Path $restore)) {
                $candidates += $bin
            }
        }
    }

    if ($candidates.Count -eq 0) {
        return $null
    }

    return ($candidates | Sort-Object -Descending | Select-Object -First 1)
}

function Add-ToSessionPath {
    param([string]$PathToAdd)
    if ([string]::IsNullOrWhiteSpace($PathToAdd)) {
        return
    }
    $currentParts = ($env:Path -split ';')
    if ($currentParts -contains $PathToAdd) {
        return
    }
    $env:Path = "$PathToAdd;$env:Path"
}

function Persist-UserPath {
    param([string]$PathToAdd)
    if ([string]::IsNullOrWhiteSpace($PathToAdd)) {
        return
    }

    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($null -eq $userPath) {
        $userPath = ""
    }

    $parts = ($userPath -split ';' | Where-Object { $_ -ne "" })
    if ($parts -contains $PathToAdd) {
        Write-Step "El PATH de usuario ya contiene: $PathToAdd"
        return
    }

    $newPath = if ([string]::IsNullOrWhiteSpace($userPath)) {
        $PathToAdd
    } else {
        "$userPath;$PathToAdd"
    }

    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    Write-Step "PATH de usuario actualizado. Reinicia terminales nuevas para aplicar cambio permanente."
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\.."))
$loadAllPath = Join-Path $PSScriptRoot "load_all.py"

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $backendVenvPython = Join-Path $repoRoot "apps\backend\.venv\Scripts\python.exe"
    if (Test-Path $backendVenvPython) {
        $PythonExe = $backendVenvPython
    } else {
        $PythonExe = "python"
    }
}

if (-not (Test-Path $loadAllPath)) {
    throw "No se encontro load_all.py en: $loadAllPath"
}

Write-Step "Verificando archivos de entrada..."
$requiredFiles = @(
    (Join-Path $repoRoot "data\02 - Practica 3 Dataset Flights.csv"),
    (Join-Path $repoRoot "data\input\cost_matrix_economy.csv"),
    (Join-Path $repoRoot "data\input\cost_matrix_first_class.csv"),
    (Join-Path $repoRoot "data\input\time_matrix.csv")
)

foreach ($file in $requiredFiles) {
    if (-not (Test-Path $file)) {
        throw "Falta archivo requerido: $file"
    }
}

$passengersPath = Join-Path $repoRoot "data\input\passengers.csv"
if (-not (Test-Path $passengersPath) -and -not $AllowMissingPassengers) {
    throw "Falta passengers.csv en data/input. Usa -AllowMissingPassengers si deseas continuar sin pasajeros."
}

Write-Step "Preparando herramientas PostgreSQL (pg_dump / pg_restore)..."
$cloneAvailable = Test-PgToolsAvailable
$pgBin = $null
if (-not $cloneAvailable) {
    $pgBin = Resolve-PgBinPath
    if ($pgBin) {
        Add-ToSessionPath -PathToAdd $pgBin
        $cloneAvailable = Test-PgToolsAvailable
        if ($cloneAvailable) {
            Write-Step "Herramientas PostgreSQL detectadas en: $pgBin"
            if ($PersistPgPathUser) {
                Persist-UserPath -PathToAdd $pgBin
            }
        }
    }
}

if (-not $cloneAvailable) {
    Write-Warning "No se detectaron pg_dump/pg_restore. NODE_2 se cargara por fallback (mas lento)."
    Write-Warning "Instala PostgreSQL client tools o agrega su carpeta bin al PATH para acelerar NODE_2."
}

$args = @()
if (-not $RunValidations) {
    $args += "--skip-validations"
}
if ($AllowMissingPassengers) {
    $args += "--allow-missing-passengers"
}
if ($NoCloneNode2FromNode1) {
    $args += "--no-clone-node2-from-node1"
}

Write-Step "Comando preparado: $PythonExe $loadAllPath $($args -join ' ')"
if ($DryRun) {
    Write-Step "DryRun activo: no se ejecuta la carga."
    exit 0
}

Write-Step "Ejecutando carga completa optimizada..."
Push-Location $repoRoot
try {
    & $PythonExe $loadAllPath @args
    if ($LASTEXITCODE -ne 0) {
        throw "load_all.py finalizo con codigo $LASTEXITCODE"
    }
    Write-Step "Carga finalizada correctamente."
} finally {
    Pop-Location
}
