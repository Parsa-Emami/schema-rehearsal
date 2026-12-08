# Experimental remediation candidate; not a published runtime image.
FROM postgres@sha256:5f667e716d3899b935aa34bea216fafc64aab6aa26636dae2db76881b526e614
RUN test -x /usr/local/bin/gosu && test "$(id -u postgres)" = 70 && test "$(id -g postgres)" = 70 \
    && rm /usr/local/bin/gosu /usr/local/bin/su-exec \
    && test ! -e /usr/local/bin/gosu && test ! -L /usr/local/bin/su-exec
USER 70:70
