Shader "HiddenAgenda/CrtFeed"
{
    Properties
    {
        _MainTex ("Feed", 2D) = "black" {}
        _Intensity ("Intensity", Range(0, 1)) = 0.7
        _ScanlineDensity ("Scanline Density", Range(20, 1000)) = 240
        _Noise ("Noise", Range(0, 1)) = 0.08
        _TrackingRoll ("Tracking Roll", Range(0, 1)) = 0
        _Chroma ("Chroma Fringe", Range(0, 8)) = 1.5
        _Vignette ("Vignette", Range(0, 2)) = 0.8
        _Signal ("Signal", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" }
        LOD 50
        Pass
        {
            ZWrite Off
            Cull Back

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_MainTex);
            SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float4 _MainTex_TexelSize;
                float _Intensity;
                float _ScanlineDensity;
                float _Noise;
                float _TrackingRoll;
                float _Chroma;
                float _Vignette;
                float _Signal;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.uv = TRANSFORM_TEX(input.uv, _MainTex);
                return output;
            }

            float Hash21(float2 value)
            {
                value = frac(value * float2(123.34, 456.21));
                value += dot(value, value + 45.32);
                return frac(value.x * value.y);
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 centered = input.uv * 2.0 - 1.0;
                float2 warped = centered * (1.0 + 0.035 * dot(centered, centered));
                float2 uv = warped * 0.5 + 0.5;
                float pixelOffset = _Chroma * _Intensity * _MainTex_TexelSize.x;

                half3 image;
                image.g = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv).g;
                image.r = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv + float2(pixelOffset, 0)).r;
                image.b = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv - float2(pixelOffset, 0)).b;

                float grain = Hash21(floor(input.uv * _ScreenParams.xy) + floor(_Time.y * 60.0));
                float scanline = 0.82 + 0.18 * sin(input.uv.y * _ScanlineDensity * 6.2831853);
                image *= lerp(1.0, scanline, _Intensity);
                image += (grain - 0.5) * _Noise * _Intensity;

                if (_Intensity > 0.2)
                {
                    float bandPosition = frac(_Time.y * 0.24);
                    float band = 1.0 - smoothstep(0.0, 0.12, abs(input.uv.y - bandPosition));
                    image += band * _TrackingRoll * 0.14;
                }

                float edgeDistance = distance(input.uv, float2(0.5, 0.5));
                float vignette = saturate(1.0 - smoothstep(0.34, 0.72, edgeDistance));
                image *= 0.92 + 0.08 * vignette - _Vignette * (1.0 - vignette) * 0.25;

                half3 phosphor = half3(0.498, 0.749, 0.557);
                image = lerp(image, image * phosphor, 0.10 * _Intensity);
                half3 staticNoise = grain.xxx;
                image = lerp(staticNoise, image, _Signal);
                return half4(saturate(image), 1.0);
            }
            ENDHLSL
        }
    }
}
