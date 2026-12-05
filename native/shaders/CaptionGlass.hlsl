sampler2D mask : register(s0);
sampler2D scene : register(s1);

float4 main(float2 uv : TEXCOORD) : COLOR
{
    float2 direction = 2.0 * uv - 1.0;
    float2 edge = saturate((abs(direction) - 0.50) * 2.0);
    float2 displaced = saturate(uv - direction * edge * edge * float2(0.10, 0.19));
    float4 transmitted = tex2D(scene, displaced);
    float4 reflected = float4(0.69, 0.80, 0.94, 1.0) * (edge.y * edge.y * saturate(0.5 - direction.y) * 0.19);
    float visibility = lerp(0.32, 1.0, max(edge.x, edge.y));
    return (transmitted + reflected * (1.0 - transmitted.a)) * (tex2D(mask, uv).a * visibility);
}
