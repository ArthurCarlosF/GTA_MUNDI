$ErrorActionPreference='Stop'
$ProjectRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$msvc=Join-Path $ProjectRoot 'Dependencies\MSVC\VC\Tools\MSVC\14.38.33130'
$sdk='C:\Program Files (x86)\Windows Kits\10'
$env:INCLUDE="$msvc\include;$sdk\Include\10.0.22621.0\ucrt;$sdk\Include\10.0.22621.0\shared;$sdk\Include\10.0.22621.0\um"
$env:LIB="$msvc\lib\x64;$msvc\lib\onecore\x64;$sdk\Lib\10.0.22621.0\ucrt\x64;$sdk\Lib\10.0.22621.0\um\x64"
$env:PATH="$msvc\bin\Hostx64\x64;$env:PATH"
Push-Location $ProjectRoot
try {
 & "$msvc\bin\Hostx64\x64\cl.exe" /nologo /std:c++17 /EHsc /W4 Tests\core_tests.cpp /Fe:Tests\core_tests.exe /Fo:Tests\core_tests.obj
 if ($LASTEXITCODE -ne 0) {throw 'C++ compilation failed'}
 & .\Tests\core_tests.exe
 if ($LASTEXITCODE -ne 0) {throw 'C++ tests failed'}
} finally {Pop-Location}
