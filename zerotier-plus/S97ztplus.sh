#!/bin/sh
case ${1-} in
    start) exec /koolshare/ztplus/ctl startup;;
    stop|kill) exec /koolshare/ztplus/ctl stop;;
esac
