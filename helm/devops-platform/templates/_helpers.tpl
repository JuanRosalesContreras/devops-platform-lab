{{/*
Nombre del recurso basado en el release.
*/}}
{{- define "devops-platform.fullname" -}}
{{- printf "%s-api" .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{/*
Etiquetas utilizadas por los selectores.
*/}}
{{- define "devops-platform.selectorLabels" -}}
app: devops-platform-api
app.kubernetes.io/instance: {{ .Release.Name | quote }}
{{- end }}

{{/*
Etiquetas comunes de los recursos.
*/}}
{{- define "devops-platform.labels" -}}
{{ include "devops-platform.selectorLabels" . }}
app.kubernetes.io/name: {{ .Chart.Name | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
{{- end }}
