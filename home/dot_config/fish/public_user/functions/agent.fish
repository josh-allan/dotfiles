function agent --description "Restart, load or unload a user agent (launchd or systemd --user)"
    if test (count $argv) -ne 2; or not contains -- "$argv[1]" restart load unload
        echo "Usage: agent restart|load|unload <name>" >&2
        return 1
    end
    set -l action $argv[1]
    set -l name $argv[2]

    if test (uname) != Darwin
        switch $action
            case restart
                systemctl --user restart $name
            case load
                systemctl --user enable --now $name
            case unload
                systemctl --user disable --now $name
        end
        return
    end

    set -l labels
    for label in (__agent_labels)
        contains -- $name $label (__agent_short_name $label); and set -a labels $label
    end
    switch (count $labels)
        case 0
            echo "No agent named $name in ~/Library/LaunchAgents" >&2
            return 1
        case 1
        case '*'
            echo "$name matches several agents, use the full label: $labels" >&2
            return 1
    end

    set -l domain gui/(id -u)
    switch $action
        case restart
            launchctl kickstart -k $domain/$labels
        case load
            launchctl bootstrap $domain $HOME/Library/LaunchAgents/$labels.plist
        case unload
            launchctl bootout $domain/$labels
    end
end

function __agent_labels
    set -l plists $HOME/Library/LaunchAgents/*.plist
    path basename -- $plists | path change-extension ''
end

function __agent_short_name --description "Drop the reverse-DNS owner: com.josh.backup is backup"
    string replace -r '^[^.]+\.[^.]+\.' '' -- $argv
end

function __agent_names
    if test (uname) = Darwin
        __agent_short_name (__agent_labels)
    else
        set -l units $HOME/.config/systemd/user/*.{service,timer}
        path basename -- $units
    end
end

complete -c agent -f
complete -c agent -n __fish_is_first_arg -a 'restart load unload'
complete -c agent -n '__fish_is_nth_token 2' -a '(__agent_names)'
