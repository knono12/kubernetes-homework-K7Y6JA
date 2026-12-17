# Kubernetes Two-Tier Web Application (Nginx, Python, HPA & Helm)

**Namespace / Neptun-kód:** `k7y6ja`  
**Docker Hub image:** `knono12/python-homework` (`1.0`, `2.0`)  
**Helm Chart:** `k7y6jahw` (`helm/webapp`)

---

## 1. Alkalmazás áttekintése

A projekt egy többkomponensű, kétrétegű, felhőnatív webalkalmazást valósít meg, konténerizál és telepít Kubernetes klaszterre a dedikált `k7y6ja` namespace-be. A rendszer három fő komponensből áll:

* **Nginx frontend (`nginx-frontend`):** A hivatalos `nginx` Docker image-et használja, amelynek konfigurációja és HTML-oldala Kubernetes `ConfigMap`-ből (`nginx-config`) érkezik. A `/` útvonalon statikus HTML főoldalt szolgál ki, valamint reverse proxyként továbbítja az `/api/*` és `/health` kéréseket a Python backend felé a Kubernetes belső Service DNS-nevén keresztül. Kívülről egy `NodePort` típusú Service-en (`31212`-es port) érhető el.
* **Python backend (`python-backend`):** Egy könnyűsúlyú Flask HTTP API saját Docker image-ben (`knono12/python-homework`), `APP_MODE=server` üzemmódban. Négy végpontot biztosít: `/api/message`, `/api/info`, `/api/compute` (CPU-igényes prímszám-számítás, legfeljebb 15 másodperces futási idővel) és `/health` (amelyet a Kubernetes `readinessProbe` és `livenessProbe` ellenőrzései használnak). Belső `ClusterIP` Service (`python-backend:8080`) mögött fut, példányszámát HPA szabályozza (2–5 replika között).
* **Python terhelésgenerátor (`python-load-generator`):** Pontosan ugyanazt a Docker image-et használja újra, mint a backend, de `APP_MODE=load-generator` módban. Minden terhelési paraméterét `ConfigMap`-ből (`load-generator-config`) kapja, és a `requests` könyvtár, valamint a `ThreadPoolExecutor` segítségével párhuzamos HTTP-kéréseket küld közvetlenül a `http://python-backend:8080/api/compute` címre, ezzel mérhető CPU-terhelést és HPA-skálázást generálva.

A teljes Kubernetes infrastruktúra egy paraméterezhető Helm chartba (`helm/webapp`) is be van csomagolva, amelyhez egy automatizált telepítő szkript (`deploy.sh`) tartozik.

---

## 2. Architektúra

### Rendszerábra

```text
                        Külső kliens (böngésző / curl)
                                      |
                         http://<NODE-IP>:31212
                                      v
+-----------------------------------------------------------------------------+
|                           Namespace: k7y6ja                                 |
|                                                                             |
|   +-----------------------------------+      +--------------------------+   |
|   |  Service: nginx-frontend          |      | ConfigMap: nginx-config  |   |
|   |  Típus: NodePort (80 -> 31212)    |      | (nginx.conf, index.html) |   |
|   +-----------------+-----------------+      +------------+-------------+   |
|                     |                                     | volumeMount     |
|                     v                                     v                 |
|   +---------------------------------------------------------------------+   |
|   |  Deployment: nginx-frontend (1 replika, hivatalos nginx image)      |   |
|   |  / (HTML oldal) | Reverse proxy /api/* & /health -> Service DNS     |   |
|   +----------------------------------+----------------------------------+   |
|                                      |                                      |
|                                      | HTTP Service DNS-en keresztül        |
|                                      | http://python-backend:8080           |
|                                      v                                      |
|   +---------------------------------------------------------------------+   |
|   |  Service: python-backend (Típus: ClusterIP, port 8080 -> 5000)      |   |
|   +----------------------------------+----------------------------------+   |
|                                      ^                                      |
|                                      | Közvetlen belső HTTP (/api/compute)  |
|        +-----------------------------+-----------------------------+        |
|        |                                                           |        |
|        v                                                           |        |
|   +-----------------------------------+   +-----------------------------+   |
|   | Deployment: python-backend        |   | Deployment:                 |   |
|   | Replikák: 2 - 5 (HPA által)       |   | python-load-generator (1)   |   |
|   | Image: knono12/python-homework    |   | Ugyanaz az image            |   |
|   | APP_MODE=server (port 5000)       |   | APP_MODE=load-generator     |   |
|   +-----------------+-----------------+   +--------------+--------------+   |
|                     ^                                    ^                  |
|                     | CPU alapú skálázás (50% cél)       | envFrom          |
|   +-----------------+-----------------+   +--------------+--------------+   |
|   | HPA: python-hpa (autoscaling/v2)  |   | ConfigMap:                  |   |
|   | minReplicas: 2 | maxReplicas: 5   |   | load-generator-config       |   |
|   +-----------------------------------+   +-----------------------------+   |
+-----------------------------------------------------------------------------+
```

### Repository felépítése

```text
kubernetes-homework/
├── python-app/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── nginx/
│   ├── index.html
│   └── nginx.conf
├── k8s/
│   ├── python-deployment.yaml
│   ├── python-service.yaml
│   ├── python-hpa.yaml
│   ├── nginx-configmap.yaml
│   ├── nginx-deployment.yaml
│   ├── nginx-service.yaml
│   ├── load-generator-configmap.yaml
│   └── load-generator-deployment.yaml
├── helm/
│   └── webapp/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── README.md
│       └── templates/
│           ├── python-deployment.yaml
│           ├── python-service.yaml
│           ├── python-hpa.yaml
│           ├── nginx-configmap.yaml
│           ├── nginx-deployment.yaml
│           ├── nginx-service.yaml
│           ├── load-generator-configmap.yaml
│           └── load-generator-deployment.yaml
├── screenshots/
├── deploy.sh
└── README.md
```

---

## 3. Docker image készítése

A `python-backend` és a `python-load-generator` is ugyanazt a Docker image-et használja, amely a `python-app/Dockerfile` fájlból készül (`python:3.11-slim` alapimage-dzsel). Az alkalmazás induláskor az `APP_MODE` környezeti változó alapján választ üzemmódot (`server` vagy `load-generator`), és az `5000`-es portot teszi elérhetővé.

### Az `1.0`-s verzió buildelése és feltöltése

```bash
cd python-app
docker build -t knono12/python-homework:1.0 .
docker push knono12/python-homework:1.0
```

### A `2.0`-s verzió buildelése és feltöltése (rolling update kísérlethez)

Miután az `/api/message` üzenetét `"Hello from Python v2.0!"` értékre, az `/api/info` verziószámát pedig `"2.0"`-ra módosítottam:

```bash
cd python-app
docker build -t knono12/python-homework:2.0 .
docker push knono12/python-homework:2.0
```

---

## 4. Kubernetes telepítés

Az alap Kubernetes YAML manifestek a `k8s/` mappában találhatók, és a `k7y6ja` namespace-be települnek.

### Kezdeti telepítés

```bash
kubectl create namespace k7y6ja
kubectl apply -f k8s/
```

### Ellenőrzés

```bash
kubectl get all -n k7y6ja
kubectl get hpa -n k7y6ja
```

Az alkalmazás külső elérése az Nginx `NodePort` Service-en keresztül (`node-1` IP-cím: `10.254.0.88`, NodePort: `31212`):

```bash
curl [http://10.254.0.88:31212/](http://10.254.0.88:31212/)
curl [http://10.254.0.88:31212/api/message](http://10.254.0.88:31212/api/message)
curl [http://10.254.0.88:31212/api/info](http://10.254.0.88:31212/api/info)
curl "[http://10.254.0.88:31212/api/compute?seconds=3](http://10.254.0.88:31212/api/compute?seconds=3)"
curl [http://10.254.0.88:31212/health](http://10.254.0.88:31212/health)
```

### Konfigurációfrissítés, rolling update és rollback

* **Nginx HTML ConfigMap frissítése (az Nginx image újrafordítása nélkül):**
  ```bash
  kubectl apply -f k8s/nginx-configmap.yaml
  kubectl rollout restart deployment nginx-frontend -n k7y6ja
  kubectl rollout status deployment nginx-frontend -n k7y6ja
  ```
* **Python backend rolling update (`1.0` -> `2.0`) és visszaállítás (`rollback`):**
  ```bash
  kubectl apply -f k8s/python-deployment.yaml
  kubectl rollout status deployment python-backend -n k7y6ja
  kubectl rollout history deployment python-backend -n k7y6ja

  # Visszaállítás az előző revízióra (v1.0)
  kubectl rollout undo deployment python-backend -n k7y6ja
  kubectl rollout status deployment python-backend -n k7y6ja
  ```

---

## 5. Terhelésgenerálás

A `python-load-generator` Deployment ugyanazt a `knono12/python-homework` image-et futtatja `APP_MODE="load-generator"` beállítással. Minden terhelési paraméter a `load-generator-config` ConfigMapben van tárolva, és `envFrom` segítségével kerül be a konténer környezeti változói közé:

| Paraméter | Leírás | Kezdeti érték |
| :--- | :--- | :--- |
| `BACKEND_URL` | A Python backend belső Kubernetes Service DNS-címe | `http://python-backend:8080` |
| `REQUEST_INTERVAL` | Két kéréscsomag közötti várakozási idő (másodperc) | `1` |
| `COMPUTE_DURATION` | Egy `/api/compute` prímszám-számítás időtartama (másodperc) | `5` |
| `CONCURRENT_REQUESTS` | Egy csomagban párhuzamosan indított kérések száma (`ThreadPoolExecutor`) | `3` |

Mivel a ConfigMapből betöltött környezeti változók nem frissülnek automatikusan egy már futó konténerben, a ConfigMap módosítása után újra kell indítani a terhelésgenerátor Deploymentet:

```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment python-load-generator -n k7y6ja
kubectl logs deployment/python-load-generator -n k7y6ja
```

### Terhelési kísérletek összefoglalása

| Kísérlet | ConfigMap beállítások (`INTERVAL` / `DURATION` / `CONCURRENT`) | Megfigyelt viselkedés |
| :--- | :--- | :--- |
| **Alacsony terhelés** | Hosszabb szünet (`20s`), rövid számítás (`1s`), alacsony párhuzamosság (`1`) | A backend CPU-terhelése ~`10–11%`-ra (1m–20m / Pod) esett vissza; a HPA `2` replikán tartotta a backendet. |
| **Közepes terhelés** | Kezdeti terhelés (`1s` / `5s` / `3`) | A backend CPU-kihasználtsága jelentősen megugrott (~`206%` a requesthez képest, 154m–411m / Pod), ami elindította a HPA felskálázást. |
| **Magas terhelés** | Rövid szünet (`1s`), hosszú számítás (`10s`), magas párhuzamosság (`10`) | Erős CPU-terhelés (`271%`–`369%` a requesthez képest, 340m–447m / Pod mind az 5 replikán); a HPA elérte és tartotta a maximális `5` replikát (`ScalingLimited: TooManyReplicas`). |

---

## 6. Erőforrás-kezelés

Mindhárom Deployment explicit CPU- és memóriaigényeket (`requests`) és felső korlátokat (`limits`) tartalmaz:

| Komponens | CPU Request | CPU Limit | Memória Request | Memória Limit |
| :--- | :--- | :--- | :--- | :--- |
| `python-backend` | `100m` | `500m` | `128Mi` | `256Mi` |
| `nginx-frontend` | `50m` | `250m` | `64Mi` | `128Mi` |
| `python-load-generator` | `50m` | `200m` | `64Mi` | `128Mi` |

Az erőforrás-felhasználás figyelése az alábbi parancsokkal történt:

```bash
kubectl top pods -n k7y6ja
kubectl top nodes
```

### Elméleti kérdések megválaszolása

1. **Mi a különbség a CPU request és a CPU limit között?**  
   A **CPU request** a konténer számára garantált minimális CPU-mennyiség, amely alapján a Kubernetes ütemezője (`scheduler`) kiválasztja, melyik node-on fér el a Pod. A **CPU limit** a felső korlát, amelynél több CPU-időt a konténer akkor sem használhat el, ha a node-on éppen lenne szabad kapacitás.
2. **Mi történik, ha egy konténer a CPU limitjénél több CPU-t próbál használni?**  
   A CPU tömöríthető (compressible) erőforrás. A Linux kernel (`cgroups`) **visszafogja (throttling)** a konténer processzorhasználatát, de nem állítja le a folyamatot – az alkalmazás tovább fut, csak lassabban.
3. **Mi történik, ha egy konténer túllépi a memória limitjét?**  
   A memória nem tömöríthető erőforrás. Ha a konténer több memóriát próbál foglalni a megengedettnél, a Linux kernel OOM (Out Of Memory) kezelője leállítja a folyamatot **`OOMKilled`** állapottal (`137`-es kilépési kód), majd a Kubernetes a restart policy alapján újraindítja a konténert.
4. **Miért fontosak a CPU requestek a HPA működéséhez?**  
   A HorizontalPodAutoscaler a százalékos CPU-kihasználtságot a konténer **CPU requestjéhez viszonyítva** számolja ki (`aktuális CPU-használat / CPU request`). Ha nincs megadva CPU request, a HPA nem tud százalékos értéket számolni, így nem tud skálázni.
5. **Melyik komponensnek kell a legtöbb CPU-t fogyasztania a magas terhelésű kísérlet során?**  
   A **`python-backend`** Podoknak, mivel ezek hajtják végre az `/api/compute` végpont CPU-intenzív prímszám-számításait. Ezt a mérések is igazolták: a backend Podok `340m–447m` CPU-t fogyasztottak darabonként, miközben a `python-load-generator` csak `2m–4m`, az `nginx-frontend` pedig `0m` CPU-t használt.

---

## 7. HPA (Horizontal Pod Autoscaling)

A `python-hpa` erőforrás (`k8s/python-hpa.yaml` és `helm/webapp/templates/python-hpa.yaml`) az `autoscaling/v2` API-val skálázza a `Deployment/python-backend` komponensét:

* **Célpont:** `Deployment/python-backend`
* **Minimális replikaszám:** `2`
* **Maximális replikaszám:** `5`
* **Célmetrika:** Átlagosan `50%`-os CPU-kihasználtság a `100m`-es CPU requesthez képest (azaz átlagosan `50m` Podonként).

### A CPU request, a CPU-kihasználtság és a HPA-skálázás kapcsolata

Minden `python-backend` Pod `100m` CPU-t igényel. Amikor a Metrics Server például `369m` átlagos fogyasztást mér Podonként, a HPA ezt a request százalékában fejezi ki (`369m / 100m = 369%`). A kívánt replikaszámot az alábbi képlettel számolja ki:

$$\text{kívánt replikaszám} = \lceil \text{aktuális replikaszám} \times \frac{\text{aktuális metrikaérték}}{\text{cél metrikaérték}} \rceil$$

Az eredményt a HPA a `minReplicas` (`2`) és a `maxReplicas` (`5`) korlátok közé szorítja. Amikor a terhelés a cél alá esik, a HPA kivárja az alapértelmezett stabilizációs ablakot (~5 perc), hogy elkerülje a felesleges oda-vissza skálázást, majd fokozatosan visszacsökkenti a példányszámot `2`-re.

### HPA kísérletek

* **A kísérlet – Minimális replikaszám:** Alacsony terhelés mellett a `python-backend` stabilan `2` replikával futott.
* **B kísérlet – Felskálázás (Scale up):** Közepes és magas terhelés hatására a CPU-kihasználtság messze meghaladta az `50%`-os célértéket (`206%` -> `271%` -> `369%`). A HPA `2` -> `4` -> `5` replikára növelte a backend példányszámát (`SuccessfulRescale`), és szigorúan betartotta az `5`-ös felső határt (`ScalingLimited: TooManyReplicas`).
* **C kísérlet – Visszaskálázás (Scale down):** A terhelés csökkentése után a CPU-használat `10%–11%`-ra (`11m / 50%`) esett vissza, és a HPA automatikusan visszaskálázta a `python-backend` Deploymentet `2` replikára (`New size: 2; reason: All metrics below target`).

---

## 8. Hibatűrés

### 1. kísérlet: Python backend Pod helyreállása

A két futó backend Pod egyikét (`python-backend-65f8f4cf49-76jp2`) kézzel töröltem:

```bash
kubectl delete pod python-backend-65f8f4cf49-76jp2 -n k7y6ja
```

* **Tapasztalt eredmény:** A Deploymenthez tartozó ReplicaSet azonnal észlelte a hiányt, és másodperceken belül létrehozott egy új Podot (`python-backend-65f8f4cf49-psnss`), amely gyorsan `1/1 Running` állapotba került. A törlés közben és utána is a `curl http://10.254.0.88:31212/api/info` hívások leállás nélkül sikeresek maradtak, a Service pedig automatikusan átirányította a forgalmat a megmaradt, majd az újonnan elindult Podra is (`"hostname":"python-backend-65f8f4cf49-psnss"`).

### 2. kísérlet: Nginx frontend Pod helyreállása

A futó Nginx Podot (`nginx-frontend-68d744fcb-kqnhx`) kézzel töröltem:

```bash
kubectl delete pod nginx-frontend-68d744fcb-kqnhx -n k7y6ja
```

* **Tapasztalt eredmény:** A Kubernetes azonnal érzékelte a Pod kiesését, és másodperceken belül létrehozott egy új példányt (`nginx-frontend-68d744fcb-p4xl2`, `AGE: 4s`), igazolva a Deployment/ReplicaSet automatikus öngyógyító mechanizmusát.
* **Megjegyzés a klaszter kapacitásáról:** A teszt pillanatában a megosztott klaszter mind a négy worker node-ja 99%-os foglalt CPU-requesttel futott, ezért az új Pod átmenetileg Pending (FailedScheduling: Insufficient cpu) állapotban várakozott; amint felszabadult a szükséges 50m CPU-keret, automatikusan 1/1 Running állapotba került, és a curl http://10.254.0.88:31212/ kérés ismét hibátlanul kiszolgálta a HTML főoldalt

### Hibatűrési alapfogalmak

* **Mi a Deployment szerepe?** Deklaratív módon írja le és tartja fenn az állapotmentes alkalmazások kívánt állapotát (konténer image, replikaszám, erőforrás-limitek, rolling update stratégia és verzióelőzmények) az alatta lévő ReplicaSetek vezérlésével.
* **Mi a ReplicaSet szerepe?** Folyamatosan figyeli, hogy a label-szelektorának megfelelő Podokból valóban a kívánt darabszám fut-e; ha egy Pod hibásodik vagy törlődik, azonnal létrehoz helyette egy újat.
* **Mi a Service szerepe?** Állandó virtuális IP-címet (`ClusterIP` / `NodePort`) és DNS-nevet biztosít, és elosztja a bejövő forgalmat a szelektorának megfelelő, aktuálisan egészséges (`Ready`) Podok között, így elválasztja a klienseket a változó Pod IP-címektől.
* **Miért nem teszi tönkre véglegesen az alkalmazást egy Pod törlése?** A Deployment által kezelt Podok eldobhatók (ephemeral). Törléskor a ReplicaSet azonnal indít egy új Podot ugyanazzal a sablonnal, a Service pedig kiveszi a megszűnt Podot a végpontjai közül, a forgalmat a többi működő replikára irányítja, majd amint az új Pod `readinessProbe`-ja zöld jelzést ad, automatikusan bevonja a kiszolgálásba.
* **Mi történik a HPA replikaszámával egy Python Pod törlésekor?** Egy Pod törlése **nem csökkenti** a HPA által beállított kívánt replikaszámot. A ReplicaSet rögtön pótolja a kiesett Podot, hogy helyreállítsa a HPA által előírt példányszámot. (Ha az újraindulás pár másodperce alatt a megmaradt Podok CPU-terhelése átmenetileg megugrik, a HPA legfeljebb ideiglenesen felskálázást javasolhat, de alapvetően a kívánt replikaszám változatlan marad.)

---

## 9. Helm

Mind a 8 Kubernetes erőforrás a `helm/webapp/` mappában lévő **`k7y6jahw`** Helm chartba van csomagolva. Minden fontos beállítás (image név és tag, replikaszámok, CPU/memória requestek és limitek, NodePort, HPA paraméterek, terhelésgenerátor beállítások) a `helm/webapp/values.yaml` fájlból és a `{{ .Release.Namespace }}` sablonváltozóból töltődik be.

### Automatizált telepítő szkript (`deploy.sh`)

A `deploy.sh` ellenőrzi, hogy telepítve van-e a Helm, futtatja a `helm lint` ellenőrzést, telepíti vagy frissíti a `webapp` release-t a `k7y6ja` namespace-be (`--create-namespace`), majd kiírja a release állapotát:

```bash
./deploy.sh
```

### Kézi Helm parancsok

* **Chart ellenőrzése:**
  ```bash
  helm lint ./helm/webapp
  ```
* **Kubernetes manifestek kirenderelése:**
  ```bash
  helm template webapp ./helm/webapp --namespace k7y6ja
  ```
* **Telepítés vagy frissítés:**
  ```bash
  helm upgrade --install webapp ./helm/webapp \
    --namespace k7y6ja \
    --create-namespace
  ```
* **Release vizsgálata:**
  ```bash
  helm list -n k7y6ja
  helm status webapp -n k7y6ja
  helm get values webapp -n k7y6ja --all
  ```
* **Frissítés parancssori paraméterrel (vagy a `values.yaml` módosításával és a `./deploy.sh` újrafuttatásával):**
  ```bash
  helm upgrade webapp ./helm/webapp -n k7y6ja --set-string python.image.tag=2.0
  ```
* **Eltávolítás:**
  ```bash
  helm uninstall webapp -n k7y6ja
  ```

### Mi történik a `helm uninstall` futtatásakor?

A `helm uninstall` törli a Helm release metaadatait, valamint **minden olyan Kubernetes erőforrást, amelyet a chart hozott létre** (a 3 Deploymentet, a 2 Service-t, a 2 ConfigMapet, az 1 HPA-t, illetve a hozzájuk tartozó ReplicaSeteket és Podokat). Maga a **`k7y6ja` namespace azonban NEM törlődik** – még akkor sem, ha a `--create-namespace` kapcsolóval jött létre –, így az alkalmazás az eltávolítás után bármikor tisztán újratelepíthető a `./deploy.sh` szkript futtatásával.

---

## 10. Teszteredmények

### Ellenőrző táblázat

| # | Teszteset | Eredmény | Bizonyíték |
| :-: | :--- | :--- | :--- |
| 1 | Nginx frontend elérése (`/`) | Sikeres | `01_nginx_frontend.png` |
| 2 | `/api/message` meghívása | Sikeres | `02_python_backend-diff_hostnames.png` |
| 3 | `/api/info` többszöri meghívása (eltérő hostname-ek) | Sikeres (`7l2ll`, `4zbxd`) | `02_python_backend-diff_hostnames.png` |
| 4 | `/api/compute` meghívása | Sikeres (3,0s prímszám-számítás) | `02_python_backend-diff_hostnames.png` |
| 5 | Backend replikák ellenőrzése (>= 2 futó Pod) | Sikeres (2–5 replika) | `05_resource_monitoring.png`, `06_high_load_cpu.png` |
| 6 | Erőforrás-fogyasztás vizsgálata (`top pods` / `top nodes`) | Sikeres | `05_resource_monitoring.png`, `06_high_load_cpu.png` |
| 7 | Terhelésgenerátor terhelésének növelése | Sikeres (CPU akár 369%) | `04_load_generator_logs.png`, `06a_medium_load.png`, `06b_configmap_update_logs.png`, `06_high_load_cpu.png` |
| 8 | HPA felskálázás (max. 5 replika) | Sikeres (`2 -> 4 -> 5`) | `07_hpa_scale_up.png` |
| 9 | Terhelés csökkentése és HPA visszaskálázás | Sikeres (`5 -> 2`, 10–11% CPU) | `08_hpa_scale_down.png`, `08b_hpa_scale_down_events.png` |
| 10 | Python backend Pod törlése | Sikeres (`76jp2 -> psnss`, leállás nélkül) | `12_fault_tolerance.png` |
| 11 | Nginx frontend Pod törlése | Sikeres (`kqnhx -> p4xl2`, `1/1 Running`, `curl` sikeres) | `12b_nginx_fault_tolerance_pending.png`, `12b_nginx_fault_tolerance.png` |
| 12 | ConfigMap módosítása (Nginx és terhelésgenerátor) | Sikeres | `06b_configmap_update_logs.png`, `11_nginx_configmap_update.png` |
| 13 | Python image frissítése (`1.0 -> 2.0`) és rollback (`2.0 -> 1.0`) | Sikeres | `09_rolling_update_v2.png`, `10_rollback_v1.png` |
| 14 | Telepítés Helmmel és `./deploy.sh` szkripttel | Sikeres (`lint`, `template`, `install`, `list`, `status`) | `13a_helm_install.png`, `15a_helm_deploy_script.png` |
| 15 | Frissítés Helmmel (`1.0 -> 2.0`) | Sikeres (`REVISION: 2`, `v2.0`) | `13b_helm_upgrade.png` |
| 16 | Eltávolítás Helmmel | Sikeres (minden erőforrás törölve) | `14_helm_uninstall.png` |

---

### Képernyőképek és terminálkimenetek

#### Docker image build és feltöltés
![Docker build és push](screenshots/00_docker_build_push.png)

#### Nginx frontend és Python backend terheléselosztás
![Nginx frontend](screenshots/01_nginx_frontend.png)
![Python backend eltérő hostname-ek és compute végpont](screenshots/02_python_backend-diff_hostnames.png)

#### Terhelésgenerátor naplók és erőforrás-monitorozás
![Terhelésgenerátor naplók](screenshots/04_load_generator_logs.png)
![Erőforrás-monitorozás podok és node-ok](screenshots/05_resource_monitoring.png)

#### Közepes terhelés, ConfigMap frissítés és magas CPU-terhelés
![Közepes terhelés CPU és HPA](screenshots/06a_medium_load.png)
![Terhelésgenerátor ConfigMap frissítés és naplók](screenshots/06b_configmap_update_logs.png)
![Magas terhelés CPU és 5 backend replika](screenshots/06_high_load_cpu.png)

#### HPA felskálázás (max. 5 replikára) és visszaskálázás (2 replikára)
![HPA felskálázás describe](screenshots/07_hpa_scale_up.png)
![HPA visszaskálázás podok és top](screenshots/08_hpa_scale_down.png)
![HPA visszaskálázás események](screenshots/08b_hpa_scale_down_events.png)

#### Rolling update (`v2.0`), rollback (`v1.0`) és Nginx ConfigMap frissítés
![Rolling update v2.0](screenshots/09_rolling_update_v2.png)
![Rollback v1.0](screenshots/10_rollback_v1.png)
![Nginx ConfigMap HTML frissítés](screenshots/11_nginx_configmap_update.png)

#### Hibatűrés (Python backend és Nginx frontend Pod törlése)
![Python backend hibatűrés](screenshots/12_fault_tolerance.png)
![Nginx frontend hibatűrés és klaszter CPU-kapacitás](screenshots/12b_nginx_fault_tolerance_pending.png)
![Nginx frontend sikeres helyreállás és curl ellenőrzés](screenshots/12b_nginx_fault_tolerance.png)

#### Helm telepítés, `deploy.sh`, frissítés és eltávolítás
![Helm telepítés](screenshots/13a_helm_install.png)
![Helm frissítés v2.0](screenshots/13b_helm_upgrade.png)
![Helm eltávolítás](screenshots/14_helm_uninstall.png)
![Helm template és deploy.sh](screenshots/15a_helm_deploy_script.png)
