$ErrorActionPreference = 'Continue'
Set-Location 'C:\SOFTWARE\SEGURIDAD\dlp-lite\motor_ia'
$env:OMP_NUM_THREADS = '12'
$env:MKL_NUM_THREADS = '12'
$env:TQDM_DISABLE = '1'
$env:PYTHONUNBUFFERED = '1'
$log = 'results\train_sequence.log'
Add-Content $log ("[" + (Get-Date -Format 'HH:mm:ss') + "] reanudando secuencia (BardsAI, Hibrido-1, Hibrido-2)")
$models = @('BardsAI', 'Hibrido-1', 'Hibrido-2')
foreach ($m in $models) {
    $free = [math]::Round((Get-PSDrive C).Free / 1GB, 2)
    Add-Content $log ("[" + (Get-Date -Format 'HH:mm:ss') + "] inicio $m - libre $free GB")
    if ($free -lt 3) {
        Add-Content $log "PARADA: espacio libre < 3 GB antes de $m"
        break
    }
    & .venv\Scripts\python.exe train_all_models.py --model $m --max-rows 600 --trials 1 --outer 2 --inner 2 --epochs-cap 1 --persist *> "results\train_$m.log"
    $code = $LASTEXITCODE
    $free2 = [math]::Round((Get-PSDrive C).Free / 1GB, 2)
    Add-Content $log ("[" + (Get-Date -Format 'HH:mm:ss') + "] fin $m exit=$code - libre $free2 GB")
}
Add-Content $log ("[" + (Get-Date -Format 'HH:mm:ss') + "] secuencia terminada")
