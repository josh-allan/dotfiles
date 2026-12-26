function failed --description "Show failed systemd services with their last log lines"
    set -l found
    for scope in system user
        # Checked separately so an unreachable service manager is not reported as all clear.
        set -l units (systemctl --$scope list-units --failed --plain --no-legend)
        or return
        for unit in (string split -f1 ' ' -- $units)
            set -a found $unit
            set_color --bold red
            echo "$unit ($scope)"
            set_color normal
            journalctl --$scope -u $unit -n 20 --no-pager
            echo
        end
    end
    set -q found[1]; or echo "No failed services"
end
