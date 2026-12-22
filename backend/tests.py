"""
This file demonstrates writing tests using the unittest module. These will pass
when you run "manage.py test".

Replace this with more appropriate tests for your application.
"""
import datetime
import itertools
import json
from unittest import mock
from django.core.files.uploadedfile import SimpleUploadedFile

from django.test import TestCase, override_settings
from apps.models import App
from apps.models import Release
from apps.models import Platform, ServiceRelease, WebBundleRelease
from django.conf import settings

SMALL_GIF = (
    b'\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x00\x00\x00\x21\xf9\x04'
    b'\x01\x0a\x00\x01\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02'
    b'\x02\x4c\x01\x00\x3b'
)


class BackendViewsTestCase(TestCase):

    def setUp(self):
        App.objects.all().delete()

    def tearDown(self):
        App.objects.all().delete()

    def test_all_apps_no_apps(self):
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json())

    def test_all_apps_one_app_not_active(self):
        appobj = App.objects.create(name='myapp', fullname='MyApp')
        appobj.save()
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json())

    def test_all_apps_one_app_active_no_releases(self):
        appobj = App.objects.create(name='myapp', fullname='MyApp',
                                    active=True)
        appobj.save()
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json())

    def test_all_apps_one_app_active_with_releases(self):
        appobj = App.objects.create(name='myapp', fullname='MyApp',
                                    active=True)
        appobj.save()
        uploaded = SimpleUploadedFile('my.jar',
                                      b'hello',
                                      content_type='text/plain')
        appobj = App.objects.get(name='myapp')
        myrel = Release.objects.create(app=appobj,
                                       version='1.0',
                                       release_file=uploaded)
        myrel.save()
        appobj.update_has_releases()
        appobj.save()
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        app_json = json.loads(response.content)
        self.assertEqual(1, len(app_json))
        self.assertEqual('MyApp', app_json[0]['fullname'])
        self.assertEqual(None, app_json[0]['description'])
        self.assertEqual(appobj.icon_url, app_json[0]['icon_url'])
        self.assertEqual(appobj.page_url, app_json[0]['page_url'])
        self.assertEqual(0, app_json[0]['downloads'])
        self.assertEqual(1, len(app_json[0]['releases']))
        # TODO add checks on rest of the json document

    def test_all_apps_one_app_active_with_releases_and_icon(self):
        iconfile = SimpleUploadedFile('small.gif', SMALL_GIF,
                                      content_type='image/gif')
        appobj = App.objects.create(name='myapp', fullname='MyApp',
                                    active=True, icon=iconfile)
        appobj.save()
        appobj = App.objects.get(name='myapp')

        uploaded = SimpleUploadedFile('my.jar',
                                      b'hello',
                                      content_type='text/plain')
        myrel = Release.objects.create(app=appobj,
                                       version='1.0',
                                       release_file=uploaded)
        myrel.save()
        appobj.update_has_releases()
        appobj.save()
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        app_json = json.loads(response.content)
        self.assertEqual(1, len(app_json))
        self.assertEqual('MyApp', app_json[0]['fullname'])
        self.assertEqual(None, app_json[0]['description'])
        self.assertEqual(appobj.icon_url, app_json[0]['icon_url'])
        self.assertEqual(appobj.page_url, app_json[0]['page_url'])
        self.assertEqual(0, app_json[0]['downloads'])
        self.assertEqual(1, len(app_json[0]['releases']))
        # TODO add checks on rest of the json document


class AllAppsReleaseShapeTestCase(TestCase):
    """
    Desktop's app-list reader expects every entry in all_apps releases to be a
    downloadable jar release, and fails the whole catalog otherwise. Service and
    web apps must only ever appear with releases: [], and an app on several
    platforms lists only its desktop releases (#155). Desktop's App Manager shows
    only apps with a compatible release, so it never lists service or web apps.
    """

    def setUp(self):
        service_app = App.objects.create(name='svcapp', fullname='Service App',
                                         active=True, has_releases=True)
        ServiceRelease.objects.create(app=service_app, version='1.0',
                                      service_endpoint='https://service.example.org/svcapp')
        web_app = App.objects.create(name='webapp', fullname='Web App',
                                     active=True, has_releases=True)
        WebBundleRelease.objects.create(app=web_app, version='2.0', active=True,
                                        bundle_hash='abc123')
        jar_app = App.objects.create(name='jarapp', fullname='Jar App',
                                     active=True, has_releases=True)
        Release.objects.create(app=jar_app, version='3.0', works_with='3.10',
                               release_file=SimpleUploadedFile('jar.jar', b'hello'))

    def get_all_apps(self):
        response = self.client.get('/backend/all_apps')
        self.assertEqual(200, response.status_code)
        return {app['fullname']: app for app in response.json()}

    def test_service_and_web_apps_listed_without_releases(self):
        apps = self.get_all_apps()
        self.assertEqual({'Service App', 'Web App', 'Jar App'}, set(apps))
        self.assertEqual([], apps['Service App']['releases'])
        self.assertEqual([], apps['Web App']['releases'])

    def test_app_on_several_platforms_lists_only_its_desktop_releases(self):
        multi_app = App.objects.create(name='multiapp', fullname='Multi App', active=True, has_releases=True)
        Release.objects.create(app=multi_app, version='1.0', works_with='3.10',
                               release_file=SimpleUploadedFile('multi.jar', b'hello'))
        WebBundleRelease.objects.create(app=multi_app, version='1.1', active=True, bundle_hash='abc123')
        ServiceRelease.objects.create(app=multi_app, version='1.2', service_endpoint='https://example.org/multi')

        apps = self.get_all_apps()
        self.assertEqual({'Service App', 'Web App', 'Jar App', 'Multi App'}, set(apps))
        self.assertEqual(['1.0'], [release['version'] for release in apps['Multi App']['releases']])
        self.assertEqual('/download/multiapp/1.0', apps['Multi App']['releases'][0]['release_download_url'])
        self.assertEqual(set(apps['Jar App']), set(apps['Multi App']))

    def test_jar_app_lists_downloadable_release(self):
        releases = self.get_all_apps()['Jar App']['releases']
        self.assertEqual(1, len(releases))
        self.assertEqual('3.0', releases[0]['version'])
        self.assertEqual('3.10', releases[0]['works_with'])
        self.assertEqual('/download/jarapp/3.0', releases[0]['release_download_url'])


RELEASED = datetime.datetime(2026, 8, 24, 11, 19, 31)


@override_settings(CDN_BASE_URL='https://apps.cytoscape.org/web/')
class AppDetailsTestCase(TestCase):
    """
    /backend/app/<name> (#159): an active app's latest release on each platform
    it has active releases on, by the app page's rules: the newest Desktop and
    Web release, and the Service release with the highest version.
    """

    def setUp(self):
        self.app = App.objects.create(name='networkanalyzer', fullname='NetworkAnalyzer', active=True)

    def add_release(self, platform, version, days_old=0, active=True, app=None):
        app = app or self.app
        if platform == Platform.DESKTOP:
            release = Release.objects.create(app=app, version=version, works_with='3.10', active=active,
                                             release_file=SimpleUploadedFile(app.name + '.jar', b'hello'))
        elif platform == Platform.WEB:
            release = WebBundleRelease.objects.create(app=app, version=version, active=active,
                                                      bundle_hash='abc123')
        else:
            release = ServiceRelease.objects.create(app=app, version=version, active=active,
                                                    service_endpoint='https://service.example.org/' + version)
        # created is auto_now_add, so set it after the insert
        type(release).objects.filter(pk=release.pk).update(
            created=RELEASED - datetime.timedelta(days=days_old))
        return release

    def get_details(self, name='networkanalyzer'):
        response = self.client.get('/backend/app/' + name)
        self.assertEqual(200, response.status_code)
        return response.json()

    def test_app_on_every_platform(self):
        self.add_release(Platform.DESKTOP, '4.6.0')
        self.add_release(Platform.WEB, '1.0')
        self.add_release(Platform.SERVICE, '1.2')
        platforms = {
            'desktop': {'latest_version': '4.6.0', 'released': '2026-08-24T11:19:31',
                        'download_url': '/download/networkanalyzer/4.6.0'},
            'web': {'latest_version': '1.0',
                    'manifest_url': 'https://apps.cytoscape.org/web/networkanalyzer/1.0/manifest.json'},
            'service': {'latest_version': '1.2', 'service_endpoint': 'https://service.example.org/1.2'},
        }
        self.assertEqual({'name': 'networkanalyzer', 'fullname': 'NetworkAnalyzer',
                          'page_url': '/apps/networkanalyzer', 'platforms': platforms},
                         self.get_details())

    def test_desktop_only_app(self):
        self.add_release(Platform.DESKTOP, '4.6.0')
        self.assertEqual({'desktop': {'latest_version': '4.6.0', 'released': '2026-08-24T11:19:31',
                                      'download_url': '/download/networkanalyzer/4.6.0'}},
                         self.get_details()['platforms'])

    def test_lists_only_the_platforms_the_app_has_releases_on(self):
        for count in range(1, len(Platform.values) + 1):
            for platforms in itertools.combinations(Platform.values, count):
                with self.subTest(platforms=platforms):
                    name = 'app' + ''.join(platforms)
                    app = App.objects.create(name=name, fullname=name, active=True)
                    for platform in platforms:
                        self.add_release(platform, '1.0', app=app)
                    self.assertEqual(list(platforms), list(self.get_details(name)['platforms']))

    def test_inactive_releases_left_out(self):
        self.add_release(Platform.DESKTOP, '4.6.0', days_old=1)
        self.add_release(Platform.DESKTOP, '4.7.0', active=False)
        self.add_release(Platform.WEB, '1.0', active=False)
        self.add_release(Platform.SERVICE, '1.2', active=False)
        self.assertEqual({'desktop': {'latest_version': '4.6.0', 'released': '2026-08-23T11:19:31',
                                      'download_url': '/download/networkanalyzer/4.6.0'}},
                         self.get_details()['platforms'])

    def test_desktop_and_web_latest_is_newest_release(self):
        self.add_release(Platform.DESKTOP, '4.6.0', days_old=30)
        self.add_release(Platform.DESKTOP, '4.5.1', days_old=0)
        self.add_release(Platform.WEB, '1.1', days_old=30)
        self.add_release(Platform.WEB, '1.0.1', days_old=0)
        platforms = self.get_details()['platforms']
        self.assertEqual('4.5.1', platforms['desktop']['latest_version'])
        self.assertEqual('1.0.1', platforms['web']['latest_version'])

    def test_service_latest_is_highest_version(self):
        self.add_release(Platform.SERVICE, '1.10', days_old=5)
        self.add_release(Platform.SERVICE, '1.9', days_old=1)
        self.assertEqual({'service': {'latest_version': '1.10',
                                      'service_endpoint': 'https://service.example.org/1.10'}},
                         self.get_details()['platforms'])

    def test_active_app_without_releases_lists_no_platforms(self):
        self.assertEqual({}, self.get_details()['platforms'])

    def test_release_deactivated_during_the_request(self):
        # an editor can deactivate a release after the app lookup has found the
        # app's platforms and before that platform's releases are read
        self.add_release(Platform.DESKTOP, '4.6.0')
        self.add_release(Platform.SERVICE, '1.2')
        releases_for_display = App.releases_for_display

        def deactivate_desktop_first(app, platform):
            Release.objects.filter(app=app).update(active=False)
            return releases_for_display(app, platform)

        with mock.patch.object(App, 'releases_for_display',
                               deactivate_desktop_first):
            platforms = self.get_details()['platforms']
        service = {'latest_version': '1.2',
                   'service_endpoint': 'https://service.example.org/1.2'}
        self.assertEqual({'service': service}, platforms)

    def test_inactive_app_not_found(self):
        self.add_release(Platform.DESKTOP, '4.6.0')
        self.app.active = False
        self.app.save()
        self.assertEqual(404, self.client.get('/backend/app/networkanalyzer').status_code)

    def test_unknown_app_not_found(self):
        self.assertEqual(404, self.client.get('/backend/app/nosuchapp').status_code)
