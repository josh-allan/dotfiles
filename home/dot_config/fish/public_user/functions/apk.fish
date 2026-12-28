function apk --description "Install an APK on the connected phone (default: the project's newest)"
    if test (count $argv) -gt 1
        echo "Usage: apk [file]" >&2
        return 1
    end

    set -l file $argv[1]
    if test -z "$file"
        set -l root (git rev-parse --show-toplevel 2>/dev/null; or pwd)
        # Build output is usually gitignored. Unsigned and test APKs are not the app.
        set file (fd --no-ignore --type f --extension apk --exclude node_modules --exclude intermediates \
            --exclude '*androidTest*' --exclude '*-unsigned.apk' . $root --exec-batch ls -t)[1]
        if test -z "$file"
            echo "No APK found in $root" >&2
            return 1
        end
    end

    set -l attached (adb devices | string match -r '^.+\t.+$' | string match -v 'emulator-*')
    set -l phones
    set -l hardware
    for serial in (string replace -rf '\tdevice$' '' -- $attached)
        # One phone can be connected twice, by IP address and by mDNS name.
        set -l id (adb -s $serial shell getprop ro.serialno </dev/null)
        contains -- "$id" $hardware; and continue
        set -a hardware "$id"
        set -a phones $serial
    end

    switch (count $phones)
        case 0
            echo "No phone connected" (string replace \t ' ' -- $attached) >&2
            return 1
        case 1
            echo "Installing $file on $phones"
            adb -s $phones install -r $file
        case '*'
            echo "Several phones connected: $phones" >&2
            return 1
    end
end
