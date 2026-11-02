# Referências e decisões
- WGS84 NGA: https://earth-info.nga.mil/index.php?action=wgs84&dir=wgs84 — a=6378137m, 1/f=298.257223563.
- Epic SetGravityDirection: https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/SetGravityDirection?application_version=5.5
- Epic Chaos Vehicles: https://dev.epicgames.com/documentation/unreal-engine/chaos-vehicles
- PROJ ellipsoids: https://proj.org/en/stable/usage/ellipsoids.html
- OpenStreetMap: https://www.openstreetmap.org/copyright — atribuição e ODbL para dados; incluir créditos visíveis antes de distribuir cenário real.
Avaliação: CharacterMovement nativo evita reimplementar locomoção; Chaos Vehicles evita física automotiva própria; PROJ pode servir como referência independente em validações futuras.
Nenhum asset Google Maps/Street View foi utilizado. Não há texturas ou modelos externos.
