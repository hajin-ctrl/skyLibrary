# Host firewall plan (operator applied, not automatic)
Use Ubuntu host nginx, only API bound to 127.0.0.1; no published PostgreSQL, Redis or Ollama ports. Use Docker Engine >=28 and disallow direct routing; verify from a separate host. Docker port forwarding may bypass UFW (official Docker docs). Set provider security group first, preserve SSH via trusted source CIDR, then use UFW default deny incoming/allow outgoing. Review IPv6 rules separately. Example commands (substitute verified addresses; do not run verbatim):

```
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from <admin CIDR> to any port 22 proto tcp
sudo ufw allow from <tester CIDR> to any port 443 proto tcp
sudo ufw allow from <admin CIDR> to any port 443 proto tcp
sudo ufw enable
sudo ufw status verbose
```

Nginx binds explicit interface address and denies non-allowlisted IPs, separately restricts admin+ready. No public `0.0.0.0/0`, no proxy/CDN until trustworthy client-IP design is reviewed. SSH key-only access; maintain recovery console. Never expose Docker socket or API port; docker group = host root equivalent. Check `ss -lntp`, `docker compose ps`, external port scan from authorized tester host and unauthorized test host. Outbound API/SMTP/model networks require provider firewall review. No automatic firewall application in this package to avoid lockout. Production public exposure blocked.
