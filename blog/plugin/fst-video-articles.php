<?php
/**
 * Plugin Name: FST Video Articles
 * Description: Turns each FreeStatisticalTools YouTube tutorial into a scheduled blog article with the video embedded. Reads finished articles from the fst-youtube repository. Only ever adds posts; it never edits or deletes existing ones.
 * Version: 1.0.0
 * Requires at least: 6.0
 * Requires PHP: 7.4
 * Author: FreeStatisticalTools.com
 * License: GPL-2.0-or-later
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

const FSTV_FEED  = 'https://raw.githubusercontent.com/bibinxavier/fst-youtube/main/blog/';
const FSTV_HOOK  = 'fstv_check';
const FSTV_DONE  = 'fstv_done';   // article key => post ID. Kept so a deleted article never comes back.
const FSTV_LOG   = 'fstv_log';
const FSTV_OPTS  = 'fstv_opts';

function fstv_opts() {
	return wp_parse_args( get_option( FSTV_OPTS, array() ), array( 'on' => 1, 'hours' => 12, 'per_day' => 1 ) );
}
register_activation_hook( __FILE__, function () {
	add_option( FSTV_DONE, array(), '', false );
	if ( ! wp_next_scheduled( FSTV_HOOK ) ) { wp_schedule_event( time() + 60, 'hourly', FSTV_HOOK ); }
} );
register_deactivation_hook( __FILE__, function () { wp_clear_scheduled_hook( FSTV_HOOK ); } );

function fstv_get_json( $file ) {
	$r = wp_safe_remote_get( FSTV_FEED . $file . '?t=' . time(), array( 'timeout' => 20, 'limit_response_size' => 1048576 ) );
	if ( is_wp_error( $r ) ) { return $r; }
	$code = wp_remote_retrieve_response_code( $r );
	if ( 200 !== (int) $code ) { return new WP_Error( 'fstv_http', "HTTP $code for $file" ); }
	$d = json_decode( wp_remote_retrieve_body( $r ), true );
	return is_array( $d ) ? $d : new WP_Error( 'fstv_json', "Unreadable file $file" );
}
function fstv_is_id( $id ) { return is_string( $id ) && preg_match( '/^[A-Za-z0-9_-]{11}$/', $id ); }

/** true = public or unlisted, false = private, scheduled or deleted, WP_Error = YouTube not reachable. */
function fstv_video_public( $id ) {
	$r = wp_safe_remote_get( 'https://www.youtube.com/oembed?format=json&url=' . rawurlencode( "https://www.youtube.com/watch?v=$id" ), array( 'timeout' => 15 ) );
	if ( is_wp_error( $r ) ) { return new WP_Error( 'fstv_yt', 'could not reach YouTube, will retry (' . $r->get_error_message() . ')' ); }
	$code = (int) wp_remote_retrieve_response_code( $r );
	if ( 200 === $code ) { return true; }
	return in_array( $code, array( 400, 401, 403, 404 ), true ) ? false : new WP_Error( 'fstv_yt', "YouTube answered HTTP $code, will retry" );
}

add_action( FSTV_HOOK, 'fstv_run' );
function fstv_run() {
	$o = fstv_opts();
	if ( empty( $o['on'] ) ) { return array( 'Paused.' ); }
	if ( get_transient( 'fstv_lock' ) ) { return array( 'Already running.' ); }
	set_transient( 'fstv_lock', 1, 5 * MINUTE_IN_SECONDS );
	$log = array();
	$index = fstv_get_json( 'index.json' );
	if ( is_wp_error( $index ) ) {
		$log[] = 'Could not read the article list: ' . $index->get_error_message();
	} else {
		$done = (array) get_option( FSTV_DONE, array() );
		$made = 0;
		foreach ( (array) ( $index['articles'] ?? array() ) as $key ) {
			if ( ! is_string( $key ) || ! preg_match( '/^[a-z0-9-]{5,120}$/', $key ) || isset( $done[ $key ] ) ) { continue; }
			if ( $made >= max( 1, (int) $o['per_day'] ) ) { break; }
			$a = fstv_get_json( $key . '.json' );
			if ( is_wp_error( $a ) ) { $log[] = "$key: " . $a->get_error_message(); continue; }
			$id = fstv_create( $key, $a, $o );
			if ( is_wp_error( $id ) ) { $log[] = "$key: " . $id->get_error_message(); continue; }
			$done[ $key ] = $id;
			update_option( FSTV_DONE, $done, false );
			$log[] = "$key: article scheduled for " . get_the_date( 'j M Y H:i', $id ) . ' (site time).';
			$made++;
		}
		if ( ! $log ) { $log[] = 'Nothing new.'; }
	}
	update_option( FSTV_LOG, array( 'time' => time(), 'lines' => array_slice( $log, 0, 20 ) ), false );
	delete_transient( 'fstv_lock' );
	return $log;
}

/** Next free slot at least $hours from now, leaving the chosen gap after the last video article. */
function fstv_slot( $o ) {
	$t = time() + max( 1, (int) $o['hours'] ) * HOUR_IN_SECONDS;
	$last = get_posts( array( 'post_type' => 'post', 'post_status' => array( 'future', 'publish' ), 'numberposts' => 1, 'orderby' => 'date', 'order' => 'DESC', 'meta_key' => '_fstv_key' ) );
	if ( $last ) {
		$gap = (int) floor( DAY_IN_SECONDS / max( 1, (int) $o['per_day'] ) ) - 2 * HOUR_IN_SECONDS;
		$t   = max( $t, (int) get_post_timestamp( $last[0] ) + max( HOUR_IN_SECONDS, $gap ) );
	}
	return $t;
}

function fstv_create( $key, $a, $o ) {
	foreach ( array( 'title', 'slug', 'html', 'excerpt', 'seo_title', 'meta_desc', 'video_id' ) as $f ) {
		if ( empty( $a[ $f ] ) || ! is_string( $a[ $f ] ) ) { return new WP_Error( 'fstv_field', "missing $f" ); }
	}
	if ( ! fstv_is_id( $a['video_id'] ) ) { return new WP_Error( 'fstv_id', 'bad video id' ); }
	$slug = sanitize_title( $a['slug'] );
	$same = get_posts( array( 'name' => $slug, 'post_type' => 'post', 'post_status' => 'any', 'numberposts' => 1, 'fields' => 'ids' ) );
	if ( $same ) { return new WP_Error( 'fstv_dup', "a post with the address /$slug/ already exists (ID {$same[0]}); skipped" ); }
	$public = fstv_video_public( $a['video_id'] );
	if ( is_wp_error( $public ) ) { return $public; }
	if ( ! $public ) { return new WP_Error( 'fstv_wait', 'waiting, the video is not public on YouTube' ); }

	$cat = get_term_by( 'slug', sanitize_title( $a['category'] ?? '' ), 'category' );
	$t   = fstv_slot( $o );
	$admin = get_user_by( 'id', 1 );
	if ( ! $admin ) { $u = get_users( array( 'role' => 'administrator', 'number' => 1 ) ); $admin = $u ? $u[0] : null; }
	$html = wp_kses_post( $a['html'] );
	$meta = array(
		'_fstv_key'        => $key,
		'_fstv_video'      => $a['video_id'],
		'_fstv_video_name' => sanitize_text_field( $a['video_title'] ?? $a['title'] ),
		'_fstv_video_date' => sanitize_text_field( $a['video_date'] ?? '' ),
		'_fst_seo_title'   => sanitize_text_field( $a['seo_title'] ),
		'_fst_meta_desc'   => sanitize_text_field( $a['meta_desc'] ),
		'_fst_primary_tool' => sanitize_text_field( $a['primary_tool'] ?? '' ),
	);
	$id = wp_insert_post( wp_slash( array(
		'post_type'     => 'post',
		'post_status'   => 'future',
		'post_title'    => sanitize_text_field( $a['title'] ),
		'post_name'     => $slug,
		'post_content'  => "<!-- wp:html -->\n$html\n<!-- /wp:html -->",
		'post_excerpt'  => sanitize_textarea_field( $a['excerpt'] ),
		'post_author'   => $admin ? $admin->ID : 0,
		'post_date_gmt' => gmdate( 'Y-m-d H:i:s', $t ),
		'post_date'     => get_date_from_gmt( gmdate( 'Y-m-d H:i:s', $t ) ),
		'post_category' => $cat ? array( $cat->term_id ) : array(),
		'tags_input'    => array_map( 'sanitize_text_field', array_slice( array_filter( (array) ( $a['tags'] ?? array() ), 'is_string' ), 0, 5 ) ),
		'meta_input'    => $meta,
	) ), true );
	if ( is_wp_error( $id ) ) { return $id; }
	fstv_cover( $id, $a['video_id'], $meta['_fstv_video_name'] );
	return $id;
}

/** Use the video's own YouTube cover as the featured image. A failure here never blocks the article. */
function fstv_cover( $post_id, $vid, $alt ) {
	require_once ABSPATH . 'wp-admin/includes/file.php';
	require_once ABSPATH . 'wp-admin/includes/media.php';
	require_once ABSPATH . 'wp-admin/includes/image.php';
	foreach ( array( 'maxresdefault', 'hqdefault' ) as $size ) {
		$img = media_sideload_image( "https://i.ytimg.com/vi/$vid/$size.jpg", $post_id, $alt, 'id' );
		if ( ! is_wp_error( $img ) ) {
			set_post_thumbnail( $post_id, $img );
			update_post_meta( $img, '_wp_attachment_image_alt', $alt );
			return;
		}
	}
}

/** [fst_video id="..." title="..." short="1"] : responsive, lazy, privacy-enhanced player. */
add_shortcode( 'fst_video', function ( $at ) {
	$at = shortcode_atts( array( 'id' => '', 'title' => 'Video tutorial', 'short' => '' ), $at, 'fst_video' );
	if ( ! fstv_is_id( $at['id'] ) ) { return ''; }
	$ratio = $at['short'] ? '9/16;max-width:320px' : '16/9';
	return '<figure class="fst-video" style="margin:1.5em auto;' . ( $at['short'] ? 'max-width:320px' : '' ) . '"><iframe src="https://www.youtube-nocookie.com/embed/' . esc_attr( $at['id'] ) . '?rel=0" title="' . esc_attr( $at['title'] ) . '" loading="lazy" style="display:block;width:100%;height:auto;border:0;border-radius:12px;aspect-ratio:' . $ratio . '" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></figure>';
} );

add_action( 'wp_head', function () {
	if ( ! is_singular( 'post' ) ) { return; }
	$id  = get_queried_object_id();
	$vid = get_post_meta( $id, '_fstv_video', true );
	if ( ! fstv_is_id( $vid ) ) { return; }
	$d = array(
		'@context'     => 'https://schema.org',
		'@type'        => 'VideoObject',
		'name'         => get_post_meta( $id, '_fstv_video_name', true ),
		'description'  => get_post_meta( $id, '_fst_meta_desc', true ),
		'thumbnailUrl' => array( "https://i.ytimg.com/vi/$vid/hqdefault.jpg" ),
		'uploadDate'   => gmdate( 'c', strtotime( (string) get_post_meta( $id, '_fstv_video_date', true ) ) ?: get_post_timestamp( $id ) ),
		'embedUrl'     => "https://www.youtube.com/embed/$vid",
	);
	echo '<script type="application/ld+json">' . wp_json_encode( $d, JSON_HEX_TAG | JSON_UNESCAPED_SLASHES ) . "</script>\n";
} );

add_action( 'admin_menu', function () {
	add_management_page( 'Video Articles', 'Video Articles', 'manage_options', 'fst-video-articles', 'fstv_page' );
} );
function fstv_page() {
	if ( ! current_user_can( 'manage_options' ) ) { return; }
	if ( isset( $_POST['fstv'] ) && check_admin_referer( 'fstv' ) ) {
		if ( 'save' === $_POST['fstv'] ) {
			update_option( FSTV_OPTS, array(
				'on'      => empty( $_POST['on'] ) ? 0 : 1,
				'hours'   => min( 72, max( 1, absint( $_POST['hours'] ?? 12 ) ) ),
				'per_day' => min( 3, max( 1, absint( $_POST['per_day'] ?? 1 ) ) ),
			) );
			echo '<div class="notice notice-success"><p>Saved.</p></div>';
		} else {
			echo '<div class="notice notice-info"><p>' . implode( '<br>', array_map( 'esc_html', fstv_run() ) ) . '</p></div>';
		}
	}
	if ( ! wp_next_scheduled( FSTV_HOOK ) ) { wp_schedule_event( time() + 60, 'hourly', FSTV_HOOK ); }
	$o = fstv_opts(); $l = get_option( FSTV_LOG );
	echo '<div class="wrap"><h1>Video Articles</h1><p>Checks every hour for a new article and schedules it once its video is public on YouTube.</p><form method="post">';
	wp_nonce_field( 'fstv' );
	echo '<p><label><input type="checkbox" name="on" value="1" ' . checked( $o['on'], 1, false ) . '> Create articles automatically</label></p>';
	echo '<p><label>Review time before an article goes live: <input type="number" name="hours" min="1" max="72" value="' . (int) $o['hours'] . '"> hours</label></p>';
	echo '<p><label>Most articles per day: <input type="number" name="per_day" min="1" max="3" value="' . (int) $o['per_day'] . '"></label></p>';
	echo '<p><button class="button button-primary" name="fstv" value="save">Save</button> <button class="button" name="fstv" value="run">Check now</button></p></form>';
	if ( $l ) { echo '<h2>Last check: ' . esc_html( human_time_diff( $l['time'] ) ) . ' ago</h2><p>' . implode( '<br>', array_map( 'esc_html', $l['lines'] ) ) . '</p>'; }
	$posts = get_posts( array( 'post_type' => 'post', 'post_status' => 'any', 'numberposts' => 15, 'meta_key' => '_fstv_key' ) );
	if ( $posts ) {
		echo '<h2>Recent video articles</h2><table class="widefat striped"><thead><tr><th>Article</th><th>Status</th><th>Date</th></tr></thead><tbody>';
		foreach ( $posts as $p ) { echo '<tr><td><a href="' . esc_url( get_edit_post_link( $p ) ) . '">' . esc_html( get_the_title( $p ) ) . '</a></td><td>' . esc_html( $p->post_status ) . '</td><td>' . esc_html( get_the_date( 'j M Y H:i', $p ) ) . '</td></tr>'; }
		echo '</tbody></table>';
	}
	echo '</div>';
}
