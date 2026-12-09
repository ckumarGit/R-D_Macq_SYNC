# Run the command and extract branch names
sh get_branches.sh 30 | grep chaithanya | cut -d',' -f1 | while read branch; do
  # Delete the branch locally
  git branch -d "$branch"
  
  # Delete the branch remotely
  git push origin --delete "$branch"
done
