function rnvim --description "Open nvim on a remote host over SSH"
    if test (count $argv) -eq 0
        echo "Usage: rnvim [host] [nvim args or paths...]  (a leading path opens on server)" >&2
        return 1
    end
    string match -qr '^[/~]' -- $argv[1]; and set -p argv server

    # Fish expands ~ to the local home, which may not exist on the host. SSH commands
    # start in the remote home, so home paths are sent relative to it.
    set -l home (string escape --style=regex -- $HOME)
    set -l remote_command nvim
    for arg in $argv[2..]
        set -a remote_command (string replace -r -- "^($home|~)(/|\$)" ./ $arg | string escape)
    end

    ssh -t $argv[1] "$remote_command"
end

function __rnvim_remote_paths
    set -l host (commandline -xpc)[2]
    string match -qr '^[/~]' -- "$host"; or test -z "$host"; and set host server
    set -l token (commandline -ct | string unescape)
    set -l dir (string match -r -- '^.*/' "$token")
    set -l remote_dir .
    test -n "$dir"; and set remote_dir (string replace -r -- '^~/' ./ $dir | string escape)

    # Hidden files are offered only once a dot is typed, as with local paths.
    set -l flags -1pL
    string match -qr -- '(^|/)\.[^/]*$' "$token"; and set flags -1ApL

    # An unreachable host must not hang the command line or prompt for a password.
    set -l entries (command ssh -o BatchMode=yes -o ConnectTimeout=2 -- $host "command ls $flags -- $remote_dir" 2>/dev/null </dev/null)
    for entry in $entries
        echo -- "$dir$entry"
    end
end

complete -c rnvim -f
complete -c rnvim -n __fish_is_first_arg -a '(__fish_print_hostnames)'
complete -c rnvim -n 'not __fish_is_first_arg; or string match -qr "^[/~]" -- (commandline -ct)' -a '(__rnvim_remote_paths)'
