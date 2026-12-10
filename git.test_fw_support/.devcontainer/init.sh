#!/bin/bash
# initializeCommand: runs on the HOST before the container is created.
# Detects host OS via $HOME and exports SOURCE/TARGET mount vars for devcontainer.json.
#
# Mac:   HOME=/Users/username
#   SOURCE_HOST_PROJECTS_DIR = /Users/username/projects
#   TARGET_HOST_PROJECTS_DIR = /Users/username/projects
#
# Linux: HOME=/home/username
#   SOURCE_HOST_PROJECTS_DIR = /home/username/projects
#   TARGET_HOST_PROJECTS_DIR = /home/username/projects
#
# Windows/WSL2: HOME=/mnt/c/Users/username
#   SOURCE_HOST_PROJECTS_DIR = C:\Users\username\projects  (Windows path Docker needs as source)
#   TARGET_HOST_PROJECTS_DIR = /mnt/c/Users/username/projects  (WSL2 path inside container)
#
# HOST_PROJECTS_DIR = TARGET_HOST_PROJECTS_DIR (path as seen inside the container)
# TEST_WORKDIR is always $HOST_PROJECTS_DIR/test_workdir

if [[ "$HOME" == /mnt/[a-z]/* ]]; then
    # Windows/WSL2: HOME=/mnt/c/Users/username
    drive="${HOME:5:1}"                       # c
    rest="${HOME:6}"                          # /Users/username
    win_path="${drive^^}:${rest//\//\\}"      # C:\Users\username
    export SOURCE_HOST_PROJECTS_DIR="${win_path}\\projects"
    export TARGET_HOST_PROJECTS_DIR="/mnt/${drive}${rest}/projects"
else
    # Mac (/Users/username) or Linux (/home/username): source == target
    export SOURCE_HOST_PROJECTS_DIR="$HOME/projects"
    export TARGET_HOST_PROJECTS_DIR="$HOME/projects"
    mkdir -p "$SOURCE_HOST_PROJECTS_DIR"
fi

export HOST_PROJECTS_DIR="$TARGET_HOST_PROJECTS_DIR"
