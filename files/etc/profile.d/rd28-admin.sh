# Xiaomi RD28: remind the administrator when root has no password.
if [ "$(id -u 2>/dev/null)" = 0 ] && grep -q '^root::' /etc/shadow 2>/dev/null; then
	echo "*** root has NO password: run 'passwd' now (LuCI and SSH are open on the LAN) ***"
fi
