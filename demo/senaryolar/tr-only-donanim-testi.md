# Mac ARM64 ve Windows x64 Bellek Gözlemleri

## Boşta Bellek İadesi
E03 MCP sunucusu modelleri ayrı bir `spawn` alt sürecinde çalıştırır. Varsayılan 300 saniyelik boşta kalma süresi dolduğunda alt süreç kapatılır ve yaklaşık 1,9 GiB model belleği işletim sistemine geri verilir; ana MCP süreci yaklaşık 72 MiB düzeyinde kalır.
