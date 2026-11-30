@echo off
rem Get the latest version of the project from GitHub.
rem Figures re-created on this computer are first reset, because the versions on GitHub are the same analysis
rem and git would otherwise refuse to update them.
git restore figures
git pull
