from django.contrib import admin
from .models import Videojuego, SesionJWT

admin.site.register(Videojuego)

@admin.register(SesionJWT)
class SesionJWTAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'creada', 'expira', 'revocada')
    list_filter = ('revocada',)
    search_fields = ('usuario__username',)
    readonly_fields = ('usuario', 'refresh_jti', 'creada', 'expira', 'revocada')
    actions = ['revocar']

    def has_add_permission(self, request):
        return False

    @admin.action(description='Revocar sesiones seleccionadas')
    def revocar(self, request, queryset):
        cantidad = queryset.update(revocada=True)
        self.message_user(request, f'{cantidad} sesiones revocadas.')
