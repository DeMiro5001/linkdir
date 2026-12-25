from django.test import TestCase, Client
from django.urls import reverse, resolve
from django.contrib.auth.models import User

from .models import LinkCategory, Link
from . import views


class LinkCategoryModelTest(TestCase):
    """Tests for the LinkCategory model."""

    def setUp(self):
        self.category = LinkCategory.objects.create(
            name='Development',
            description='Development resources',
            order=1,
            color='#0d6efd',
        )

    def test_category_creation(self):
        """A category is created with the expected attributes."""
        self.assertEqual(self.category.name, 'Development')
        self.assertEqual(self.category.description, 'Development resources')
        self.assertEqual(self.category.order, 1)
        self.assertEqual(self.category.color, '#0d6efd')

    def test_category_str(self):
        """The string representation is the category name."""
        self.assertEqual(str(self.category), 'Development')

    def test_category_ordering(self):
        """Categories are ordered by order then name."""
        LinkCategory.objects.create(name='Design', order=0)
        LinkCategory.objects.create(name='Docs', order=2)
        categories = list(LinkCategory.objects.all())
        self.assertEqual(
            [c.name for c in categories],
            ['Design', 'Development', 'Docs'],
        )


class LinkModelTest(TestCase):
    """Tests for the Link model."""

    def setUp(self):
        self.category = LinkCategory.objects.create(name='Tools', order=0)
        self.link = Link.objects.create(
            title='GitHub',
            url='https://github.com',
            description='Code hosting',
            category=self.category,
            icon_class='fab fa-github',
            order=1,
        )

    def test_link_creation(self):
        """A link is created with the expected attributes."""
        self.assertEqual(self.link.title, 'GitHub')
        self.assertEqual(self.link.url, 'https://github.com')
        self.assertEqual(self.link.description, 'Code hosting')
        self.assertEqual(self.link.category, self.category)
        self.assertEqual(self.link.icon_class, 'fab fa-github')
        self.assertEqual(self.link.order, 1)

    def test_link_str(self):
        """The string representation is the link title."""
        self.assertEqual(str(self.link), 'GitHub')

    def test_link_authenticated_only_defaults_to_false(self):
        """authenticated_only defaults to False for new links."""
        self.assertFalse(self.link.authenticated_only)

    def test_link_cascade_delete_with_category(self):
        """Deleting a category cascades to its links."""
        link_id = self.link.id
        self.category.delete()
        self.assertFalse(Link.objects.filter(id=link_id).exists())

    def test_link_ordering(self):
        """Links are ordered by category order, order, then title."""
        cat2 = LinkCategory.objects.create(name='B', order=1)
        Link.objects.create(title='Z Link', url='https://z.example.com', category=cat2, order=0)
        Link.objects.create(title='A Link', url='https://a.example.com', category=cat2, order=0)
        links = list(Link.objects.all())
        self.assertEqual([l.title for l in links], ['GitHub', 'A Link', 'Z Link'])


class LinkIconClassTest(TestCase):
    """Tests for the icon_class cleaning logic in Link.save() and clean_icon_class()."""

    def setUp(self):
        self.category = LinkCategory.objects.create(name='Test', order=0)

    def test_clean_icon_class_extracts_from_html_snippet(self):
        """An <i class="..."></i> snippet is reduced to its class list."""
        link = Link(
            title='Test',
            url='https://example.com',
            category=self.category,
            icon_class='<i class="fas fa-external-link-alt"></i>',
        )
        cleaned = link.clean_icon_class(link.icon_class)
        self.assertEqual(cleaned, 'fas fa-external-link-alt')

    def test_clean_icon_class_passes_plain_classes_through(self):
        """Plain class strings are returned as-is (stripped)."""
        link = Link(
            title='Test',
            url='https://example.com',
            category=self.category,
            icon_class='fas fa-link',
        )
        cleaned = link.clean_icon_class(link.icon_class)
        self.assertEqual(cleaned, 'fas fa-link')

    def test_clean_icon_class_empty_defaults_to_fas_fa_link(self):
        """An empty icon_class falls back to the default."""
        link = Link(title='Test', url='https://example.com', category=self.category)
        cleaned = link.clean_icon_class('')
        self.assertEqual(cleaned, 'fas fa-link')

    def test_save_cleans_icon_class_from_html(self):
        """Saving a link with an HTML snippet cleans icon_class automatically."""
        link = Link.objects.create(
            title='Test',
            url='https://example.com',
            category=self.category,
            icon_class='<i class="fas fa-download"></i>',
        )
        self.assertEqual(link.icon_class, 'fas fa-download')

    def test_save_preserves_plain_icon_class(self):
        """Saving a link with plain classes leaves them unchanged."""
        link = Link.objects.create(
            title='Test',
            url='https://example.com',
            category=self.category,
            icon_class='fas fa-link',
        )
        self.assertEqual(link.icon_class, 'fas fa-link')



class PublicPageViewTest(TestCase):
    """Tests for the public_page view (homepage)."""

    def setUp(self):
        self.client = Client()
        self.category = LinkCategory.objects.create(name='Resources', order=0)
        self.public_link = Link.objects.create(
            title='Public Link',
            url='https://public.example.com',
            category=self.category,
            authenticated_only=False,
        )
        self.private_link = Link.objects.create(
            title='Private Link',
            url='https://private.example.com',
            category=self.category,
            authenticated_only=True,
        )
        self.user = User.objects.create_user(username='testuser', password='testpass123')

    def test_public_page_returns_200(self):
        """The homepage returns HTTP 200."""
        response = self.client.get(reverse('public_page'))
        self.assertEqual(response.status_code, 200)

    def test_public_page_anonymous_hides_authenticated_only_links(self):
        """Anonymous users do not see authenticated_only links."""
        response = self.client.get(reverse('public_page'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Public Link')
        self.assertNotContains(response, 'Private Link')

    def test_public_page_authenticated_sees_all_links(self):
        """Authenticated users see all links including authenticated_only ones."""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('public_page'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Public Link')
        self.assertContains(response, 'Private Link')

    def test_public_page_context_contains_expected_keys(self):
        """The template context contains all expected settings keys."""
        response = self.client.get(reverse('public_page'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('categories', response.context)
        self.assertIn('site_title', response.context)
        self.assertIn('site_subtitle', response.context)
        self.assertIn('navbar_brand', response.context)
        self.assertIn('footer_text', response.context)
        self.assertIn('meta_description', response.context)
        self.assertIn('meta_keywords', response.context)

    def test_public_page_filtered_links_count(self):
        """filtered_links reflects the correct count for anonymous users."""
        response = self.client.get(reverse('public_page'))
        category = response.context['categories'].first()
        self.assertEqual(category.filtered_links.count(), 1)
        self.assertEqual(category.filtered_links.first(), self.public_link)


class LoginViewTest(TestCase):
    """Tests for the login view."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass123')

    def test_login_view_get_returns_200(self):
        """The login page returns HTTP 200 and contains a form."""
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'form')

    def test_login_view_post_valid_credentials_redirects(self):
        """Valid login credentials redirect to the homepage."""
        response = self.client.post(
            reverse('login'),
            {'username': 'testuser', 'password': 'testpass123'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('public_page'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_view_post_invalid_credentials_shows_error(self):
        """Invalid credentials re-render the login page with an error message."""
        response = self.client.post(
            reverse('login'),
            {'username': 'testuser', 'password': 'wrongpassword'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username or password')
        self.assertNotIn('_auth_user_id', self.client.session)


class LogoutViewTest(TestCase):
    """Tests for the logout view."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass123')

    def test_logout_view_redirects_to_homepage(self):
        """Logging out redirects to the homepage."""
        self.client.login(username='testuser', password='testpass123')
        self.assertIn('_auth_user_id', self.client.session)
        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('public_page'))
        self.assertNotIn('_auth_user_id', self.client.session)


class URLResolutionTest(TestCase):
    """Tests that URL names resolve to the correct view functions."""

    def test_public_page_url_resolves(self):
        self.assertEqual(resolve('/').func, views.public_page)

    def test_login_url_resolves(self):
        self.assertEqual(resolve('/login/').func, views.login_view)

    def test_logout_url_resolves(self):
        self.assertEqual(resolve('/logout/').func, views.logout_view)

    def test_public_page_url_name(self):
        self.assertEqual(reverse('public_page'), '/')

    def test_login_url_name(self):
        self.assertEqual(reverse('login'), '/login/')

    def test_logout_url_name(self):
        self.assertEqual(reverse('logout'), '/logout/')