{{- define "agma.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "agma.fullname" -}}
{{- .Values.fullnameOverride | default .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "agma.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
app.kubernetes.io/name: {{ include "agma.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: {{ include "agma.name" . }}
{{- end -}}

{{- define "agma.selector" -}}
app.kubernetes.io/name: {{ include "agma.name" .root }}
app.kubernetes.io/component: {{ .component }}
{{- end -}}

{{- define "agma.componentLabels" -}}
{{ include "agma.labels" .root }}
app.kubernetes.io/component: {{ .component }}
{{- end -}}

{{- define "agma.secretName" -}}
{{- .Values.model.existing_secret | default (printf "%s-model-credentials" (include "agma.fullname" .)) -}}
{{- end -}}

{{- define "agma.usesMock" -}}
{{- if empty .Values.model.endpoint }}true{{ end -}}
{{- end -}}

{{/*
Upstream TCP port for the approved endpoint: model.port when set, otherwise the
port carried by model.endpoint, otherwise 443 for https and 80 for http.
urlParse drops the port, so it is recovered from the authority. A non-numeric
port makes urlParse fail before this runs, and a bracketed IPv6 host does not
match, so it falls back to the scheme default.
*/}}
{{- define "agma.upstreamPort" -}}
{{- $parsed := urlParse .Values.model.endpoint -}}
{{- $tls := eq $parsed.scheme "https" -}}
{{- $explicitPort := "" -}}
{{- if regexMatch ":[0-9]+$" $parsed.host -}}
{{- $explicitPort = regexReplaceAll "^.*:([0-9]+)$" $parsed.host "${1}" -}}
{{- end -}}
{{- .Values.model.port | default $explicitPort | default (ternary "443" "80" $tls) | toString -}}
{{- end -}}

{{/*
Praxis gateway configuration. Rendered from the backend-neutral contract:
applications call the gateway, the gateway holds the upstream endpoint and
credential. The admin listener stays on loopback so probes use exec, not the
Service.
*/}}
{{- define "agma.praxisConfig" -}}
{{- $mock := empty .Values.model.endpoint -}}
{{- $host := "" -}}
{{- $tls := false -}}
{{- $port := "" -}}
{{- if not $mock -}}
{{- $parsed := urlParse .Values.model.endpoint -}}
{{- if not (has $parsed.scheme (list "http" "https")) -}}
{{- fail (printf "model.endpoint must start with http:// or https://, got %q" .Values.model.endpoint) -}}
{{- end -}}
{{- if not (has ($parsed.path | default "/") (list "/" "/v1" "/v1/")) -}}
{{- fail (printf "model.endpoint path must be empty or /v1, got %q" $parsed.path) -}}
{{- end -}}
{{- if $parsed.userinfo -}}
{{- fail "model.endpoint must not contain credentials; use model.api_key" -}}
{{- end -}}
{{- $host = $parsed.hostname -}}
{{- $tls = eq $parsed.scheme "https" -}}
{{- $port = include "agma.upstreamPort" . -}}
{{- end -}}
admin:
  address: "127.0.0.1:9901"
listeners:
  - name: ai-gateway
    address: "0.0.0.0:8080"
    filter_chains:
      - access-control
      - model-routing
      - upstream-credentials
filter_chains:
  - name: access-control
    filters:
      - filter: ip_acl
        allow:
{{- range .Values.praxis.allowed_client_cidrs }}
          - {{ . | quote }}
{{- end }}
  - name: model-routing
    filters:
      - filter: router
        routes:
          - path_prefix: "/v1/"
            cluster: model-backend
{{- if not $mock }}
      - filter: headers
        request_set:
          - name: Host
            value: {{ .Values.model.host_header | default $host | quote }}
{{- end }}
      - filter: load_balancer
        clusters:
          - name: model-backend
            endpoints:
{{- if $mock }}
              - {{ printf "%s-mock:8000" (include "agma.fullname" .) | quote }}
{{- else }}
              - {{ printf "%s:%s" $host $port | quote }}
{{- end }}
{{- if $tls }}
            tls:
              sni: {{ .Values.model.host_header | default $host | quote }}
{{- end }}
  - name: upstream-credentials
    filters:
      - filter: credential_injection
        clusters:
          - name: model-backend
            header: Authorization
            env_var: MODEL_API_KEY
            header_prefix: "Bearer "
            strip_client_credential: true
{{- if or $mock .Values.praxis.allow_private_endpoints }}
insecure_options:
  allow_private_endpoints: true
{{- end }}
{{- end -}}
