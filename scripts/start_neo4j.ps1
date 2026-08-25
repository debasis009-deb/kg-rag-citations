# One-click Neo4j start for KG-RAG project
# Usage: right-click > Run with PowerShell, ya terminal se:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_neo4j.ps1

$neo4jHome = Join-Path $PSScriptRoot "..\neo4j"
Write-Host "Starting Neo4j from $neo4jHome ..."
Import-Module (Join-Path $neo4jHome "bin\Neo4j-Management.psd1")
Invoke-Neo4j console
