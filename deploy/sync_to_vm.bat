@echo off
REM ================================================================
REM 智慧医养大数据平台 — Windows → VM 代码同步脚本
REM ================================================================
REM 用途：将 Windows 上的 PyCharm 项目代码拷贝到 Linux VM
REM 前提：Windows 已安装 openssh（Win10 自带 scp）
REM 运行：双击 sync_to_vm.bat，或在终端执行
REM ================================================================

set VM_IP=192.168.31.100
set VM_USER=root
set VM_DIR=/opt/medical-care-platform

echo ============================================================
echo  智慧医养平台 — 代码同步到 VM (%VM_IP%)
echo ============================================================
echo.

echo [1/4] 同步 spark_jobs...
scp -r spark_jobs\health_analysis.py %VM_USER%@%VM_IP%:%VM_DIR%/spark_jobs/
if %errorlevel% neq 0 goto :error

echo [2/4] 同步 mapreduce...
scp -r mapreduce\annual_health_report.py %VM_USER%@%VM_IP%:%VM_DIR%/mapreduce/
if %errorlevel% neq 0 goto :error

echo [3/4] 同步 flume 配置...
scp -r flume\medical_care_flume.conf %VM_USER%@%VM_IP%:%VM_DIR%/flume/
if %errorlevel% neq 0 goto :error

echo [4/4] 同步 ml_models...
scp -r ml_models\pytorch_predictor.py %VM_USER%@%VM_IP%:%VM_DIR%/ml_models/
if %errorlevel% neq 0 goto :error

echo.
echo ============================================================
echo  同步完成！现在 SSH 到 VM 运行作业：
echo  ssh %VM_USER%@%VM_IP%
echo ============================================================
pause
exit /b 0

:error
echo.
echo  ❌ 同步失败！请检查：
echo    1. VM 是否已开机 (%VM_IP%)
echo    2. SSH 服务是否启动 (systemctl status sshd)
echo    3. 防火墙是否开放 22 端口
pause
exit /b 1
