from app.github_resources import extract_resources, file_resource, resource_name, route_resources


def test_resource_names_come_from_business_segments_only():
    assert resource_name('tours') == 'tour' and resource_name('categories') == 'category'
    assert resource_name('BookingItems') == 'booking item'
    assert resource_name('news') == 'news' and resource_name('addresses') == 'address'
    for structural in ('api', 'v1', ':id', '{id}', '<int:pk>', 'controllers', 'index', 'health', ''):
        assert resource_name(structural) is None
    assert route_resources('/api/v1/admin/coupons/:id') == ['admin', 'coupon']
    assert route_resources('/api/flights/{id}/seats') == ['flight']


def test_controller_and_router_files_name_resources():
    assert file_resource('src/main/java/com/x/controller/TourController.java') == 'tour'
    assert file_resource('src/modules/booking/booking.controller.ts') == 'booking'
    assert file_resource('server/routes/payment.routes.js') == 'payment'
    assert file_resource('app/api/endpoints/refunds.py') == 'refund'
    assert file_resource('src/components/Button.tsx') is None
    assert file_resource('src/components/ProductView.tsx') is None
    assert file_resource('routes/review.js') == 'review'
    assert file_resource('src/admin/AdminCouponController.java') == 'coupon'
    assert file_resource('src/booking/booking.controller.spec.ts') is None


def test_extract_resources_keeps_route_evidence_and_http_flag():
    texts = {
        'src/TourController.java': '@RestController\n@RequestMapping("/api/tours")\nclass T { @GetMapping("/{id}") Tour get(){} }',
        'routes/review.js': "router.get('/reviews', list)\nrouter.post('/reviews', create)",
        'app/routers/notify.py': '@router.get("/notifications")\ndef n(): ...',
        'src/main.py': 'print("hello")',
    }
    value = extract_resources(['src/TourController.java', 'routes/review.js', 'app/routers/notify.py',
                               'src/admin/AdminCouponController.java'], texts)
    names = [item['name'] for item in value['items']]
    assert set(names) == {'tour', 'review', 'notification', 'notify', 'coupon', 'admin'}
    assert value['httpRoutes'] is True
    tour = next(item for item in value['items'] if item['name'] == 'tour')
    assert {'kind': 'route', 'path': 'src/TourController.java', 'route': '/api/tours'} in tour['evidence']
    assert all(len(item['evidence']) <= 3 for item in value['items'])
    assert extract_resources(['README.md'], {'README.md': 'Book tours and flights'})['items'] == []


def test_demo_endpoints_are_not_functional_areas():
    for route in ('/api/hello', '/call-b', '/ping', '/demo/items'):
        assert route_resources(route) in ([], ['item'])
    assert route_resources('/demo/items') == ['item']
    assert file_resource('service-b/src/main/java/x/HelloController.java') is None


def test_sign_in_actions_group_into_auth_and_endpoint_verbs_are_dropped():
    for route in ('/api/auth/login', '/login', '/register', '/refresh-token', '/verify', '/password/forgot'):
        assert route_resources(route) == ['auth'], route
    for action in ('ask', 'confirm', 'summary', 'history', 'upload'):
        assert resource_name(action) is None, action
    assert route_resources('/api/ai/ask') == []
    assert resource_name('upload-avatar') == 'avatar'
    assert route_resources('/api/orders/{id}/confirm') == ['order']


def test_spring_method_routes_are_relative_to_the_class_prefix():
    text = ('@RestController\n@RequestMapping("/api")\npublic class ProductController {\n'
            '  @GetMapping("/products") List<Product> all() {}\n  @PostMapping("/carts/{id}") void add() {}\n}')
    value = extract_resources([], {'src/ProductController.java': text})
    routes = {e['route'] for item in value['items'] for e in item['evidence']}
    assert '/api/products' in routes and '/api/carts/{id}' in routes
    assert [item['name'] for item in value['items']] == ['cart', 'product']
