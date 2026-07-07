#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# SCAM-SHIELD VERIFY — 'docker compose up -d' SONRASI çalıştır.
# Docker'ın otomatik seçtiği ağ subnet'inin LAN'ınla çakışmadığını,
# yalnızca tek portun açık olduğunu ve servislerin sağlıklı olduğunu doğrular.
# ---------------------------------------------------------------------------
set -uo pipefail
cd "$(dirname "$0")"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
ok()   { echo -e "${GREEN}  ✓${NC} $1"; }
warn() { echo -e "${YELLOW}  ! ${NC} $1"; }
fail() { echo -e "${RED}  ✗${NC} $1"; }

echo "=== SCAM-SHIELD verify (kurulum sonrası) ==="
echo

# 1) Ağ subnet'i çakışıyor mu?  (özellikle LAN 192.168.10.0/24)
if command -v docker >/dev/null 2>&1; then
  SUBNET=$(docker network inspect scam-shield-net -f '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || echo "")
  if [ -n "${SUBNET}" ]; then
    echo "Seçilen container subnet'i: ${SUBNET}"
    if echo "${SUBNET}" | grep -qE '^192\.168\.10\.'; then
      fail "Subnet LAN'ınla (192.168.10.0/24) ÇAKIŞIYOR! 'docker compose down' yap, bana yaz."
    else
      ok "Subnet LAN 192.168.10.0/24 ile çakışmıyor."
    fi
    # Host'un diğer arayüz ağlarıyla kaba çakışma kontrolü
    # Fiziksel/gerçek host ağlarıyla çakışma kontrolü.
    # docker/köprü/sanal arayüzleri (kendi ağımız dahil) hariç tut -> yanlış alarm olmasın.
    if command -v ip >/dev/null 2>&1; then
      PREFIX=$(echo "${SUBNET}" | cut -d. -f1-2)
      if ip -o -4 addr show 2>/dev/null | grep -vE 'docker|br-|veth|flannel|cni|scam-shield' | grep -q " ${PREFIX}\."; then
        warn "Subnet ön eki (${PREFIX}.x) FİZİKSEL bir host arayüzüne benziyor — çıktıyı bana gönder."
      fi
    fi
  else
    warn "Subnet okunamadı (ağ henüz oluşmamış olabilir)."
  fi
else
  warn "docker CLI yok — subnet kontrolü atlandı."
fi

echo

# 2) Yalnızca beklenen port mu açık?
if command -v docker >/dev/null 2>&1; then
  PUB=$(docker ps --filter "name=scam-shield" --format '{{.Names}} -> {{.Ports}}')
  echo "Yayınlanan portlar:"
  echo "${PUB}" | sed 's/^/    /'
  if echo "${PUB}" | grep -q "scam-shield-redis.*0.0.0.0"; then
    fail "redis host'a açılmış görünüyor — beklenmedik, bana yaz."
  else
    ok "redis host'a kapalı (yalnız iç ağda)."
  fi
fi

echo

# 3) Sağlık
if command -v docker >/dev/null 2>&1; then
  for N in scam-shield-api scam-shield-redis; do
    ST=$(docker inspect -f '{{.State.Status}}' "$N" 2>/dev/null || echo "yok")
    if [ "$ST" = "running" ]; then ok "$N çalışıyor."; else fail "$N durumu: $ST"; fi
  done
fi

echo
echo "Dashboard:  http://<NAS-IP>:${HOST_PORT:-8092}   (ör. http://192.168.10.103:8092)"
echo "Bittiğinde ekran görüntüsü at, birlikte GitHub'a push edelim."
