function bdmigrate --description "Migrate every beads database in ~/dev to the installed bd version"
    set -l databases $HOME/dev/*/.beads/metadata.json
    if not set -q databases[1]
        echo "No beads databases in ~/dev"
        return
    end

    set -l failed
    for repo in (path dirname -- $databases | path dirname)
        set_color --bold
        path basename -- $repo
        set_color normal
        # No --force: bd refuses remote-backed schema changes because two clones that
        # migrate separately can no longer merge. --sandbox stops it pushing to the remote.
        bd --sandbox -C $repo migrate schema
        and bd --sandbox -C $repo migrate --yes
        or set -a failed (path basename -- $repo)
    end

    if set -q failed[1]
        echo "Not migrated: $failed" >&2
        return 1
    end
end
