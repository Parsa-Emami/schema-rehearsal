# BuildKit fetches only checksum-pinned inputs. RUN instructions stay offline.
FROM scratch AS security-updates
ADD --checksum=sha256:c052b732278c0ddae64ae49c1e1c0c0243a2657402a3dbd2028d6e75f24b1c8b https://dl-cdn.alpinelinux.org/alpine/v3.25/main/x86_64/busybox-1.38.0-r13.apk /x86_64/
ADD --checksum=sha256:dff14c9e59422138bc9317b8a6eedaf23aae8ed05b82b02a7d3a1dbf12cad7a4 https://dl-cdn.alpinelinux.org/alpine/v3.25/main/x86_64/busybox-binsh-1.38.0-r13.apk /x86_64/
ADD --checksum=sha256:5933ae84f4ad0d1e60752ff39a8016e4a649f0e6817f3cb712f82234a7e97b0f https://dl-cdn.alpinelinux.org/alpine/v3.25/main/x86_64/ssl_client-1.38.0-r13.apk /x86_64/
ADD --checksum=sha256:983c76541fd9f466a2c37685e3b0c6214c5646284cfbfcb66a02e149ea87875b https://dl-cdn.alpinelinux.org/alpine/v3.25/main/x86_64/krb5-libs-1.22.5-r0.apk /x86_64/
ADD --checksum=sha256:ddae26ba793cbfcea0a9617e116537aa0d79c297b87cf3a9bdf4c56a89e2ff8e https://dl-cdn.alpinelinux.org/alpine/v3.25/main/aarch64/busybox-1.38.0-r13.apk /aarch64/
ADD --checksum=sha256:834184c1dce3e3d47b2b3e3ef7fd81159be0da50f5c97ce4e0991bfe000d4e3a https://dl-cdn.alpinelinux.org/alpine/v3.25/main/aarch64/busybox-binsh-1.38.0-r13.apk /aarch64/
ADD --checksum=sha256:aa4b0ca60a286aec057f73f7a3d3078bb352ef3892d64c9e7f7236fccd6e7de7 https://dl-cdn.alpinelinux.org/alpine/v3.25/main/aarch64/ssl_client-1.38.0-r13.apk /aarch64/
ADD --checksum=sha256:cd05d0c7b30814471f604e57a1beeec1a15a6021e078e670d30aef75550b340f https://dl-cdn.alpinelinux.org/alpine/v3.25/main/aarch64/krb5-libs-1.22.5-r0.apk /aarch64/

# Experimental remediation candidate; not a published runtime image.
FROM postgres@sha256:5f667e716d3899b935aa34bea216fafc64aab6aa26636dae2db76881b526e614
RUN --mount=type=bind,from=security-updates,target=/updates,ro \
    test "$(cut -d. -f1,2 /etc/alpine-release)" = 3.25 \
    && apk --no-network --repositories-file /dev/null add --upgrade /updates/"$(apk --print-arch)"/*.apk
RUN test -x /usr/local/bin/gosu && test "$(id -u postgres)" = 70 && test "$(id -g postgres)" = 70 \
    && rm /usr/local/bin/gosu /usr/local/bin/su-exec \
    && test ! -e /usr/local/bin/gosu && test ! -L /usr/local/bin/su-exec
USER 70:70
