# Lives here, not beside the function, to replace the completions fish ships for Alpine's apk.
complete -c apk -f -a '(__fish_complete_path (commandline -ct) | string match -r "^.*(?:/|\.apk)(?:\t.*)?\$")'
