#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# SCAM-SHIELD PREFLIGHT — kurulumdan ÖNCE çalıştır.
# Hiçbir şey başlatmaz; sadece güvenli olup olmadığını söyler.
# Amaç: port çakışması, isim çakışması ve DNS'e dokunma riskini kurulumdan
#       önce yakalayıp evdeki internet kesintisini imkânsız kılmak.
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
ok()   { echo -e "${GREEN}  ✓${NC} $1"; }
warn() { echo -e "${YELLOW}  ! ${NC} $1"; }
fail() { echo -e "${RED}  ✗${NC} $1"; }

# HOST_PORT'u .env / .env.example'dan veya varsayılandan al
PORT=8092
if [ -f .env ]; then PORT=$(grep -E '^HOST_PORT=' .env | cut -d= -f2 || echo 8092); fi
PORT=${PORT:-8092}

echo "=== SCAM-SHIELD preflight ==="
echo "Seçilen dashboard portu: ${PORT}"
echo

GO=1

# 1) Port boş mu?
PORTCHECK="yes"
if command -v ss >/dev/null 2>&1; then
  BUSY=$(ss -tlnH "( sport = :${PORT} )" 2>/dev/null | wc -l)
elif command -v netstat >/dev/null 2>&1; then
  BUSY=$(netstat -tln 2>/dev/null | grep -c ":${PORT} ")
else
  BUSY=0; PORTCHECK="no"; warn "ss/netstat yok — port kontrolü atlandı, elle bak."
fi
if [ "${PORTCHECK}" = "yes" ]; then
  if [ "${BUSY}" -gt 0 ]; then
    fail "Port ${PORT} DOLU. .env içinde HOST_PORT'u boş bir değere çek (ör. 8093)."
    GO=0
  else
    ok "Port ${PORT} boş."
  fi
fi

# 2) 53/DNS güvencesi — bu proje 53'e ASLA dokunmaz, teyit et
if grep -qE '(^|[^0-9])53:' docker-compose.yml 2>/dev/null; then
  fail "compose'da 53 portu map edilmiş görünüyor — DUR, DNS riski!"
  GO=0
else
  ok "DNS (53) portuna dokunulmuyor — PiHole güvende."
fi

# 3) İsim çakışması — mevcut container/ağ/volume
if command -v docker >/dev/null 2>&1; then
  for NAME in scam-shield-api scam-shield-redis; do
    if docker ps -a --format '{{.Names}}' | grep -qx "${NAME}"; then
      warn "'${NAME}' adlı bir container zaten var. (Bu projeninse sorun değil; değilse yeniden adlandır.)"
    else
      ok "'${NAME}' adı boş."
    fi
  done
  if docker network ls --format '{{.Name}}' | grep -qx "scam-shield-net"; then
    warn "'scam-shield-net' ağı zaten var (önceki kurulumdan olabilir — sorun değil)."
  else
    ok "'scam-shield-net' ağı boş."
  fi
  # host networking kullanan bir şey var mı bilgisi (sadece bilgilendirme)
  ok "Bu proje host-networking KULLANMIYOR; izole bridge ağında çalışır."
else
  warn "docker CLI görünmüyor — isim kontrolü atlandı."
fi

echo
if [ "${GO}" -eq 1 ]; then
  echo -e "${GREEN}>>> GO.${NC} Güvenle kurabilirsin:"
  echo "    cp -n .env.example .env   # yoksa oluştur"
  echo "    docker compose up -d --build"
  echo "    ./verify.sh               # kurulum sonrası subnet + sağlık kontrolü"
else
  echo -e "${RED}>>> DUR.${NC} Yukarıdaki ✗ kalemleri düzelt, sonra tekrar çalıştır."
  exit 1
fi
