from django.shortcuts import get_object_or_404

from apps.models import App, Platform
from util.view_util import obj_to_dict, iter_to_dict, json_response


def _app_to_obj(app):
    """
    Create
    :param app:
    :return:
    :rtype: dict
    """
    result = obj_to_dict(app, ('fullname', 'description', 'icon_url',
                               'page_url', 'downloads', 'stars_percentage',
                               'votes', 'citation'))
    result['tags'] = [tag.fullname for tag in app.tags.all()]
    result['releases'] = iter_to_dict(app.releases, ('version', 'created_iso',
                                                     'release_download_url',
                                                     'works_with',
                                                     'hexchecksum', 'notes'))
    return result


def all_apps_func(request):
    """
    Gets all App objects that are active with releases

    :param request:
    :return: active App objects with releases in json format
    """
    all_apps = App.objects.filter(active=True)
    all_apps_fmt = [_app_to_obj(app) for app in all_apps if app.has_releases]
    return json_response(all_apps_fmt)


def _latest_release_to_obj(platform, release):
    """
    Describes 'release', the latest release of an App on 'platform'

    :param platform: one of :py:class:`~apps.models.Platform`
    :param release: a Release, WebBundleRelease or ServiceRelease
    :return:
    :rtype: dict
    """
    result = {'latest_version': release.version}
    if platform == Platform.DESKTOP:
        result['released'] = release.created_iso
        result['download_url'] = release.release_download_url
    elif platform == Platform.WEB:
        result['manifest_url'] = release.manifest_url
    elif platform == Platform.SERVICE:
        result['service_endpoint'] = release.service_endpoint
    return result


def app_details_func(request, app_name):
    """
    Gets the active App named 'app_name', with its latest release on each
    platform it has releases on, chosen as its app page does

    :param request:
    :param app_name: name of the App
    :return: App name, fullname, page_url and platforms in json format,
             or 404 if no active App has that name
    """
    app = get_object_or_404(App, active=True, name=app_name)
    result = obj_to_dict(app, ('name', 'fullname', 'page_url'))
    platforms = {}
    for platform in app.platforms:
        releases = app.releases_for_display(platform)
        # its last release can be deactivated after app.platforms was read
        if releases:
            platforms[platform] = _latest_release_to_obj(platform, releases[0])
    result['platforms'] = platforms
    return json_response(result)
